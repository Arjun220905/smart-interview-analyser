"""Regression coverage for the local recording and history contract."""

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

import api


class RecordingsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(api, "DB_PATH", directory / "history.db"))
        self.enterContext(patch.object(api, "VIDEOS_DIR", directory / "videos"))
        api.VIDEOS_DIR.mkdir()
        api._init_db()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=api.app),
                                       base_url="http://127.0.0.1")
        self.addAsyncCleanup(self.client.aclose)

    async def test_uploads_keep_distinct_media_and_questions(self):
        def analysis(path, question):
            return {"visibility_timeline": [False], "face_visibility": 0,
                    "question": question, "text": path.read_text()}

        async def upload(word):
            return await self.client.post("/analyze", files={"file": ("same.mp4", word)},
                                          data={"question": word})

        with patch.object(api, "run_analysis", analysis):
            responses = await asyncio.gather(upload("first"), upload("second"))
        first, second = [response.json() for response in responses]
        self.assertNotEqual(first["video_path"], second["video_path"])
        for row in (first, second):
            replay = await self.client.get("/videos/" + row["video_path"])
            self.assertEqual(replay.text, row["text"])
            detail = await self.client.get(f"/history/{row['history_id']}")
            self.assertEqual(detail.json()["question"], row["text"])
            self.assertEqual(detail.json()["visibility_timeline"], [False])
        await self.client.delete(f"/history/{first['history_id']}")
        self.assertEqual((await self.client.get("/videos/" + first["video_path"])).status_code, 404)
        self.assertEqual((await self.client.get("/videos/" + second["video_path"])).status_code, 200)

    async def test_only_retained_media_can_be_requested(self):
        for name in ("README.md", "interviews.db", "sample.webm"):
            self.assertEqual((await self.client.get("/videos/" + name)).status_code, 404)
        response = await self.client.get("/history", headers={"Origin": "https://example.org"})
        self.assertEqual(response.status_code, 403)
        response = await self.client.post("/analyze", files={"file": ("empty.webm", b"")})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(list(api.VIDEOS_DIR.iterdir()), [])

    async def test_old_records_have_no_substitute_replay_or_visibility(self):
        with sqlite3.connect(api.DB_PATH) as conn:
            conn.execute("INSERT INTO interview_history(timestamp, video_path) VALUES ('old', 'sample.webm')")
        data = (await self.client.get("/history/1")).json()
        self.assertIsNone(data["video_path"])
        self.assertIsNone(data["face_visibility"])
        self.assertEqual(data["visibility_timeline"], [])


class PipelineTest(unittest.TestCase):
    def test_question_and_missing_transcript(self):
        import main
        from contextlib import ExitStack
        with ExitStack() as stack:
            for name, value in (("extract_audio", None), ("speech_rate", 100),
                                ("grammar_score", (88, 1)), ("face_visibility", {})):
                stack.enter_context(patch.object(main, name, return_value=value))
            transcript = stack.enter_context(patch.object(main, "transcribe_audio", return_value="a project"))
            relevance = stack.enter_context(patch.object(main, "topic_relevance", return_value=56))
            self.assertNotIn("topic_score", main.run_analysis("first.mp4"))
            relevance.assert_not_called()
            self.assertEqual(main.run_analysis("second.mp4", "Which project?")["topic_score"], 56)
            relevance.assert_called_once_with("a project", "Which project?")
            transcript.return_value = ""
            result = main.run_analysis("silent.mp4", "Which project?")
            self.assertNotIn("topic_score", result)
            self.assertEqual(result["final_score"], 0)
            paths = [Path(call.args[0]) for call in transcript.call_args_list]
            self.assertEqual(len(set(paths)), 3)
            self.assertTrue(all(not path.parent.exists() for path in paths))
