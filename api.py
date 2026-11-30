import json
import logging
import os
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from main import run_analysis

app = FastAPI()

# ─────────────────────────────────────────
# SQLite — database setup
# ─────────────────────────────────────────
DB_PATH = "interviews.db"

def _get_db() -> sqlite3.Connection:
    """Open a connection with row_factory so rows behave like dicts."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _init_db() -> None:
    with _get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""CREATE TABLE IF NOT EXISTS interview_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            final_score REAL, grammar_score REAL, speech_rate REAL,
            speech_rate_wpm REAL, filler_count INTEGER)""")
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(interview_history)")}
        for name, kind in [("video_path", "TEXT"), ("face_visibility", "REAL"),
                           ("visibility_timeline", "TEXT"), ("question", "TEXT"),
                           ("topic_score", "REAL")]:
            if name not in columns:
                conn.execute(f"ALTER TABLE interview_history ADD COLUMN {name} {kind}")


_init_db()
VIDEOS_DIR = Path("recordings")
VIDEOS_DIR.mkdir(exist_ok=True)
MEDIA_NAME = re.compile(r"[0-9a-f]{32}\.(webm|mp4)")
SUMMARY = ("id, timestamp, final_score, grammar_score, speech_rate, speech_rate_wpm, "
           "filler_count, face_visibility, question, topic_score")


def _save_result(result):
    columns = ["timestamp", "final_score", "grammar_score", "speech_rate", "speech_rate_wpm",
               "filler_count", "face_visibility", "question", "topic_score", "video_path",
               "visibility_timeline"]
    row = dict(result, timestamp=datetime.now(timezone.utc).isoformat(),
               visibility_timeline=json.dumps(result["visibility_timeline"]))
    with _get_db() as conn:
        return conn.execute(
            f"INSERT INTO interview_history ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
            [row.get(key) for key in columns],
        ).lastrowid


GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

LOCAL_ORIGINS = [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1")
                 for port in (5173, 4173, 8000)]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.add_middleware(CORSMiddleware, allow_origins=LOCAL_ORIGINS,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])


@app.middleware("http")
async def local_browser_only(request, call_next):
    origin = request.headers.get("origin")
    if origin is not None and origin not in LOCAL_ORIGINS:
        return JSONResponse({"detail": "Use the local practice interface"}, status_code=403)
    return await call_next(request)


@app.get("/videos/{filename}")
def replay_video(filename: str):
    if not MEDIA_NAME.fullmatch(filename) or not (VIDEOS_DIR / filename).is_file():
        raise HTTPException(status_code=404, detail="Recording unavailable")
    kind = "video/webm" if filename.endswith(".webm") else "video/mp4"
    return FileResponse(VIDEOS_DIR / filename, media_type=kind,
                        headers={"X-Content-Type-Options": "nosniff"})


# ─────────────────────────────────────────
# Gemini helper  (llm-feedback + generate-question)
# ─────────────────────────────────────────
def _gemini(prompt: str) -> str:
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
    )
    try:
        text = response.text
        if text and text.strip():
            return text.strip()
    except Exception:
        pass
    try:
        for candidate in (response.candidates or []):
            for part in (candidate.content.parts or []):
                if getattr(part, "text", None):
                    return part.text.strip()
    except Exception:
        pass
    return "I'm sorry, I couldn't generate a response right now. Please try again."


# ─────────────────────────────────────────
# Local interview coach  (no external API)
# ─────────────────────────────────────────
# Each entry: (list-of-trigger-keywords, advice-string)
_COACH_RULES = [
    (
        ["star", "structure", "answer", "method", "situation", "task", "action", "result"],
        "Use the STAR method to structure every behavioural answer: describe the **Situation**, "
        "the **Task** you were responsible for, the **Action** you took, and the **Result** you "
        "achieved. Aim for 90–120 seconds per answer and always end with a measurable outcome."
    ),
    (
        ["eye contact", "eye", "contact", "look", "camera", "gaze"],
        "Maintain natural eye contact by looking directly at the camera lens — not at your own "
        "video thumbnail. A simple trick: place a small sticky note just above the camera as a "
        "reminder. Aim for 70–80 % of the time; brief glances away feel natural and human."
    ),
    (
        ["filler", "um", "uh", "like", "you know", "basically", "literally", "actually"],
        "Filler words signal nervousness. Replace them with a deliberate pause — silence sounds "
        "confident, not awkward. Practise by recording yourself and counting fillers; most people "
        "halve their count within a week of conscious practice."
    ),
    (
        ["body language", "posture", "gesture", "sit", "lean", "shoulder", "nod"],
        "Sit upright with your shoulders back and both feet flat on the floor. Lean slightly "
        "forward to show engagement. Use open hand gestures when making a point — they project "
        "confidence. Avoid crossing your arms or touching your face, which can signal anxiety."
    ),
    (
        ["confidence", "nervous", "anxiety", "scared", "fear", "stress", "calm", "relax"],
        "Before the interview take three slow, deep breaths — this activates your parasympathetic "
        "nervous system and lowers cortisol. Reframe nerves as excitement: the physical sensation "
        "is identical. Prepare two or three strong stories in advance so you always have something "
        "concrete to say, which is the fastest cure for interview anxiety."
    ),
    (
        ["grammar", "language", "sentence", "speak", "articulate", "clarity", "clear"],
        "Speak in short, complete sentences and pause between ideas. Reading quality non-fiction "
        "for 20 minutes a day measurably improves spoken grammar within weeks. Record yourself "
        "answering a practice question and listen back — you will immediately hear the patterns "
        "you want to fix."
    ),
    (
        ["technical", "coding", "algorithm", "system design", "leetcode", "data structure"],
        "For technical interviews: think out loud as you solve problems — interviewers evaluate "
        "your reasoning process, not just the final answer. Clarify requirements before writing "
        "any code. Practice on a whiteboard or shared editor so the format feels familiar. "
        "Review the top 20 algorithm patterns (sliding window, two pointers, BFS/DFS, DP) "
        "rather than memorising hundreds of individual problems."
    ),
    (
        ["keyword", "relevance", "topic", "subject", "role", "job description", "jd"],
        "Mirror the language in the job description. Recruiters and ATS systems scan for exact "
        "keywords — if the JD says 'cross-functional collaboration', use that phrase, not just "
        "'teamwork'. Prepare three to five stories that each demonstrate a different key skill "
        "from the role requirements."
    ),
    (
        ["speech rate", "speed", "fast", "slow", "pace", "wpm", "words per minute"],
        "The ideal interview speech rate is 130–160 words per minute — fast enough to sound "
        "energetic, slow enough to be understood. If you tend to rush, practise pausing for one "
        "full second after each sentence. If you speak too slowly, record yourself and aim to "
        "trim 20 % of your filler phrases, which naturally increases pace."
    ),
    (
        ["improve", "score", "better", "increase", "higher", "boost", "raise"],
        None   # handled dynamically using actual scores — see _score_based_advice()
    ),
    (
        ["prepare", "preparation", "practice", "practise", "ready", "tips", "advice", "help"],
        "The three highest-impact preparation steps are: (1) research the company's recent news "
        "and products so you can ask informed questions, (2) prepare five STAR stories that cover "
        "leadership, conflict, failure, success, and collaboration, and (3) do at least two "
        "full mock interviews out loud — silent mental rehearsal is far less effective."
    ),
    (
        ["salary", "negotiation", "offer", "compensation", "pay", "money"],
        "Never give a number first. Respond with: 'I'd love to understand the full scope of the "
        "role before discussing compensation — could you share the budgeted range?' Once you have "
        "a number, counter with the top of their range plus 10–15 %, anchoring high. Always "
        "negotiate — 85 % of employers expect it and it never costs you the offer."
    ),
    (
        ["question", "ask", "interviewer", "end", "close", "finish"],
        "Always prepare three questions for the interviewer: one about the team's biggest current "
        "challenge, one about what success looks like in the first 90 days, and one about the "
        "interviewer's own experience at the company. Asking nothing signals low interest; "
        "asking thoughtful questions is one of the strongest positive signals you can send."
    ),
]


def _score_based_advice(scores: dict) -> str:
    if scores.get("filler_count", 0):
        return "Try pausing between sentences and listen for filler words during replay."
    return "Read the transcript aloud. Check whether each sentence contributes to your example."


def _local_coach_reply(message: str, scores: Optional[dict]) -> str:
    """
    Keyword-driven local interview coach.
    Returns a helpful, specific reply without any external API call.
    """
    msg_lower = message.lower()

    # Check each rule for a keyword match
    for keywords, advice in _COACH_RULES:
        if any(kw in msg_lower for kw in keywords):
            # The "improve/score" rule is dynamic
            if advice is None:
                return _score_based_advice(scores or {})
            return advice

    if scores:
        return _score_based_advice(scores)

    # Generic fallback — no scores, no keyword match
    return (
        "Great question! Here are the three highest-impact interview habits: "
        "(1) Structure every answer with the STAR method (Situation, Task, Action, Result), "
        "(2) maintain natural eye contact with the camera lens, and "
        "(3) replace filler words with a confident pause. "
        "Consistent practice — especially recording yourself — is the fastest path to improvement."
    )


log = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


# ─────────────────────────────────────────
# /analyze
# ─────────────────────────────────────────
@app.post("/analyze")
def analyze_video(file: UploadFile = File(...), question: Optional[str] = Form(None)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".webm", ".mp4"}:
        raise HTTPException(415, "Upload an MP4 or WebM recording")
    filename = uuid4().hex + suffix
    destination = VIDEOS_DIR / filename
    # Stage alongside retained videos for an atomic move on the same filesystem.
    with TemporaryDirectory(dir=VIDEOS_DIR) as workspace:
        recording = Path(workspace) / filename
        with recording.open("wb") as stream:
            shutil.copyfileobj(file.file, stream)
        if not recording.stat().st_size:
            raise HTTPException(422, "The recording is empty")
        try:
            result = run_analysis(recording, question)
        except Exception:
            log.exception("Recording analysis failed")
            raise HTTPException(422, "Analysis failed. Check the recording has readable video and audio.")
        recording.replace(destination)
        try:
            result["video_path"] = filename
            result["history_id"] = _save_result(result)
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        return result


@app.get("/history")
def get_history():
    with _get_db() as conn:
        return [dict(row) for row in conn.execute(
            f"SELECT {SUMMARY} FROM interview_history ORDER BY id DESC")]


@app.get("/history/{record_id}")
def get_history_record(record_id: int):
    with _get_db() as conn:
        row = conn.execute(f"SELECT {SUMMARY}, video_path, visibility_timeline "
                           "FROM interview_history WHERE id=?", (record_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Session unavailable")
    data = dict(row)
    data["visibility_timeline"] = json.loads(data["visibility_timeline"] or "[]")
    if not MEDIA_NAME.fullmatch(data["video_path"] or ""):
        data["video_path"] = None
    return data


def _delete_records(record_id=None):
    where = "" if record_id is None else " WHERE id=?"
    params = () if record_id is None else (record_id,)
    with _get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        files = conn.execute("SELECT video_path FROM interview_history" + where, params).fetchall()
        if record_id is not None and not files:
            raise HTTPException(404, "Session unavailable")
        conn.execute("DELETE FROM interview_history" + where, params)
    for row in files:
        if MEDIA_NAME.fullmatch(row["video_path"] or ""):
            (VIDEOS_DIR / row["video_path"]).unlink(missing_ok=True)
    return {"deleted": record_id if record_id is not None else "all"}


@app.delete("/history")
def clear_history():
    return _delete_records()


@app.delete("/history/{record_id}")
def delete_history_record(record_id: int):
    return _delete_records(record_id)


# ─────────────────────────────────────────
# /llm-feedback  — Gemini
# ─────────────────────────────────────────
class ScoreData(BaseModel):
    final_score:       Optional[float] = 0.0
    grammar_score:     Optional[float] = 0.0
    question:          Optional[str] = None
    topic_score:       Optional[float] = None
    speech_rate:       Optional[float] = 0.0
    filler_count:      Optional[float] = 0
    text:              Optional[str]   = ""


@app.post("/llm-feedback")
async def llm_feedback(data: ScoreData):
    try:
        prompt = f"""
You are an expert interview coach AI. Analyze this candidate's interview performance and give detailed, specific, personalized feedback.

Interview Scores:
- Final Score: {data.final_score}%
- Grammar Score: {data.grammar_score}%
- Practice question: {data.question or "unspecified"}
- Question similarity: {data.topic_score if data.topic_score is not None else "unavailable"}
- Speech Rate: {data.speech_rate} words/min
- Filler Words Used: {data.filler_count}

Candidate's Actual Transcript:
\"\"\"{data.text}\"\"\"

Based on the ACTUAL transcript above, write a structured feedback report:

1. Overall Assessment (2-3 sentences referencing their actual words/content)
2. Strengths (2-3 specific bullet points based on their scores and transcript)
3. Areas for Improvement (2-3 specific bullet points with concrete suggestions)
4. Specific Tips (actionable advice based on what they actually said)
5. Encouragement (1 motivating sentence)

Be specific to THIS candidate. Do not give generic advice.
"""
        return {"llm_feedback": _gemini(prompt)}

    except Exception as e:
        print(f"LLM feedback error: {e}")
        return {"error": str(e)}


# ─────────────────────────────────────────
# /coach-chat  — fully local, no external API
# ─────────────────────────────────────────
class ChatMessage(BaseModel):
    message:     str
    last_scores: Optional[dict] = None


@app.post("/coach-chat")
async def coach_chat(data: ChatMessage):
    print(f"[coach-chat] message={data.message!r}  scores={bool(data.last_scores)}")
    try:
        reply = _local_coach_reply(data.message, data.last_scores)
        print(f"[coach-chat] reply ({len(reply)} chars): {reply[:80]}")
        return {"reply": reply}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"reply": (
            "Here's a quick tip: structure your answers using the STAR method "
            "(Situation, Task, Action, Result), maintain eye contact with the camera, "
            "and replace filler words with a confident pause. You've got this!"
        )}


# ─────────────────────────────────────────
# /generate-question  — Gemini
# ─────────────────────────────────────────
class QuestionRequest(BaseModel):
    role:       Optional[str] = "Software Engineer"
    difficulty: Optional[str] = "medium"
    category:   Optional[str] = "behavioral"


@app.post("/generate-question")
async def generate_question(data: QuestionRequest):
    log.info("[generate-question] role=%r  difficulty=%r  category=%r",
             data.role, data.difficulty, data.category)
    try:
        prompt = f"""Generate ONE {data.difficulty} {data.category} interview question for a {data.role} role.

Return ONLY a JSON object with this exact structure (no markdown, no extra text):
{{
  "question": "the interview question here",
  "tip": "one short tip on how to answer it well (1 sentence)",
  "time_limit": 90
}}"""

        text = _gemini(prompt).strip()
        log.info("[generate-question] raw Gemini response: %r", text[:120])

        # Strip markdown fences if Gemini wraps the JSON in ```
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        parsed = json.loads(text.strip())

        # Ensure the required key is present
        if "question" not in parsed:
            raise ValueError(f"Gemini response missing 'question' key: {parsed}")

        log.info("[generate-question] success: %r", parsed["question"][:80])
        return parsed

    except Exception as e:
        log.exception("[generate-question] failed, returning fallback")
        return {
            "question": "Tell me about yourself and why you're interested in this role.",
            "tip": "Use the Present-Past-Future structure: where you are now, how you got here, and where you're going.",
            "time_limit": 90
        }


# ─────────────────────────────────────────
# /interview-tips  — Gemini (new, additive)
# ─────────────────────────────────────────
@app.get("/interview-tips")
async def interview_tips():
    log.info("[interview-tips] request received")
    prompt = (
        "You are an expert interview coach. "
        "Provide exactly 3 short, practical interview tips to improve confidence and communication. "
        "Return ONLY a JSON array of 3 strings — no markdown, no extra text, no numbering.\n"
        "Example: [\"Tip one.\", \"Tip two.\", \"Tip three.\"]"
    )
    try:
        raw = _gemini(prompt).strip()
        log.info("[interview-tips] raw response: %r", raw[:120])

        # Strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        tips = json.loads(raw.strip())

        if not isinstance(tips, list):
            raise ValueError("Gemini did not return a JSON array")

        # Keep exactly 3, coerce each item to a plain string
        tips = [str(t).strip() for t in tips[:3]]
        log.info("[interview-tips] returning %d tips", len(tips))
        return {"tips": tips}

    except Exception:
        log.exception("[interview-tips] Gemini failed, returning fallback tips")
        return {
            "tips": [
                "Check camera framing and microphone level before recording.",
                "Structure every answer using the STAR method: Situation, Task, Action, Result.",
                "Replace filler words like 'um' and 'uh' with a deliberate, confident pause.",
            ]
        }
