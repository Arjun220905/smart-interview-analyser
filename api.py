from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import shutil
import json
import re
import sqlite3
import os
import numpy as np
from datetime import datetime, timezone
from google import genai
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
    """Create the interview_history table if it does not already exist."""
    with _get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS interview_history (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp        TEXT    NOT NULL,
                final_score      REAL    DEFAULT 0,
                grammar_score    REAL    DEFAULT 0,
                emotion_score    REAL    DEFAULT 0,
                eye_contact_score REAL   DEFAULT 0,
                keyword_score    REAL    DEFAULT 0,
                speech_rate      REAL    DEFAULT 0,
                speech_rate_wpm  REAL    DEFAULT 0,
                filler_count     INTEGER DEFAULT 0,
                video_path       TEXT    DEFAULT '',
                emotion_timeline TEXT    DEFAULT '[]'
            )
        """)
        # add columns to existing databases that pre-date this migration
        for col, definition in [
            ("video_path",       "TEXT DEFAULT ''"),
            ("emotion_timeline", "TEXT DEFAULT '[]'"),
        ]:
            try:
                conn.execute(f"ALTER TABLE interview_history ADD COLUMN {col} {definition}")
            except Exception:
                pass   # column already exists
        conn.commit()

_init_db()   # runs once at server startup


def _save_result(results: dict) -> int:
    """Insert one analysis result row and return the new row id."""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    timeline_json = json.dumps(results.get("emotion_timeline", []))
    with _get_db() as conn:
        cur = conn.execute("""
            INSERT INTO interview_history
                (timestamp, final_score, grammar_score, emotion_score,
                 eye_contact_score, keyword_score, speech_rate,
                 speech_rate_wpm, filler_count, video_path, emotion_timeline)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ts,
            float(results.get("final_score",       0) or 0),
            float(results.get("grammar_score",      0) or 0),
            float(results.get("emotion_score",      0) or 0),
            float(results.get("eye_contact_score",  0) or 0),
            float(results.get("keyword_score",      0) or 0),
            float(results.get("speech_rate",        0) or 0),
            float(results.get("speech_rate_wpm",    0) or 0),
            int(results.get("filler_count",         0) or 0),
            results.get("video_path", "sample.webm"),
            timeline_json,
        ))
        conn.commit()
        return cur.lastrowid


GEMINI_API_KEY = "PASTE_FRESH_KEY_FROM_NEW_ACCOUNT"
_genai_client  = genai.Client(api_key=GEMINI_API_KEY)
GEMINI_MODEL   = "gemini-1.5-flash-8b"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded videos so the browser can stream them
# GET /videos/sample.webm  →  d:\Study\smart-interview-analyser\sample.webm
_VIDEOS_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount("/videos", StaticFiles(directory=_VIDEOS_DIR), name="videos")


# ─────────────────────────────────────────
# Gemini helper  (llm-feedback + generate-question)
# ─────────────────────────────────────────
def _gemini(prompt: str) -> str:
    response = _genai_client.models.generate_content(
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
# Numpy → Python type coercion helper
# ─────────────────────────────────────────
def _clean(v):
    if isinstance(v, np.integer):  return int(v)
    if isinstance(v, np.floating): return float(v)
    return v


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
    """Return targeted advice based on which score is lowest."""
    if not scores:
        return (
            "To improve your overall score focus on the three pillars: "
            "clear structured answers (STAR method), confident eye contact with the camera, "
            "and eliminating filler words. Consistent mock-interview practice is the single "
            "fastest way to raise every metric simultaneously."
        )

    fields = {
        "eye_contact_score": (
            "eye_contact_score",
            "Your eye contact score has the most room to grow. Look directly at the camera "
            "lens rather than your screen, and aim for steady, natural contact for about "
            "70 % of your speaking time."
        ),
        "grammar_score": (
            "grammar_score",
            "Your grammar score can be improved by speaking in shorter, complete sentences "
            "and pausing between ideas. Recording yourself and listening back is the fastest "
            "way to identify and fix recurring patterns."
        ),
        "emotion_score": (
            "emotion_score",
            "Your emotion score reflects facial expressiveness. Smile naturally when "
            "appropriate, vary your tone, and let genuine enthusiasm for the role show — "
            "interviewers respond strongly to candidates who seem engaged and positive."
        ),
        "keyword_score": (
            "keyword_score",
            "Your keyword relevance score is low. Study the job description carefully and "
            "weave its exact language into your answers. Prepare stories that directly "
            "demonstrate each key skill listed in the role requirements."
        ),
        "final_score": (
            "final_score",
            "To raise your overall score, focus on your weakest individual metric first — "
            "small improvements in one area compound across the whole assessment."
        ),
    }

    # find the lowest scoring field that has a value
    lowest_key = None
    lowest_val = 101.0
    for field in ("eye_contact_score", "grammar_score", "emotion_score", "keyword_score"):
        val = scores.get(field)
        if val is not None:
            try:
                val = float(val)
                if val < lowest_val:
                    lowest_val = val
                    lowest_key = field
            except (TypeError, ValueError):
                pass

    if lowest_key and lowest_key in fields:
        return fields[lowest_key][1]

    return fields["final_score"][1]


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

    # Score-aware personalised fallback when scores are available
    if scores:
        final = scores.get("final_score", 0)
        try:
            final = float(final)
        except (TypeError, ValueError):
            final = 0

        if final >= 75:
            return (
                f"Great work — your overall score of {final:.0f}% is strong! "
                "To push even higher, focus on eliminating any remaining filler words, "
                "keeping your answers tightly structured with the STAR method, and "
                "making sure your energy and enthusiasm come through on camera."
            )
        elif final >= 50:
            return (
                f"You're making solid progress with a score of {final:.0f}%. "
                "The biggest gains usually come from improving eye contact, reducing filler "
                "words, and practising STAR-structured answers out loud until they feel natural. "
                "Try recording a full mock interview this week."
            )
        else:
            return (
                f"Your current score of {final:.0f}% gives you a lot of room to grow — "
                "and that's exciting! Start with the fundamentals: look at the camera, "
                "pause instead of saying 'um', and prepare three strong STAR stories. "
                "Even one focused practice session can move your score significantly."
            )

    # Generic fallback — no scores, no keyword match
    return (
        "Great question! Here are the three highest-impact interview habits: "
        "(1) Structure every answer with the STAR method (Situation, Task, Action, Result), "
        "(2) maintain natural eye contact with the camera lens, and "
        "(3) replace filler words with a confident pause. "
        "Consistent practice — especially recording yourself — is the fastest path to improvement."
    )


import logging

log = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


# ─────────────────────────────────────────
# /analyze
# ─────────────────────────────────────────
@app.post("/analyze")
async def analyze_video(file: UploadFile = File(...)):
    import traceback
    log.info("[analyze] received file: name=%r  content_type=%r", file.filename, file.content_type)
    try:
        # ── 1. Save upload ──────────────────────────────────────
        # Always save as .webm so MoviePy / ffmpeg use the correct demuxer.
        # Both browser WebM recordings and manually uploaded MP4 files work
        # because ffmpeg detects the actual codec from the file content.
        save_path = "sample.webm"
        with open(save_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        saved_size = os.path.getsize(save_path)
        log.info("[analyze] saved to %s  (%d bytes)", save_path, saved_size)

        if saved_size == 0:
            return {"error": "Uploaded file is empty. Please record or upload a valid video."}

        if saved_size < 1024:
            log.warning("[analyze] file is very small (%d bytes) — may be corrupt", saved_size)

        # ── 2. Run analysis pipeline ──────────────────────────────
        log.info("[analyze] starting run_analysis()")
        results = run_analysis()
        log.info("[analyze] run_analysis() complete")

        # 1. Rename 'emotions' → 'emotion_distribution'
        results["emotion_distribution"] = results.pop("emotions", {})

        # 2. emotion_timeline → list of plain strings
        timeline = results.get("emotion_timeline", [])
        results["emotion_timeline"] = [
            e if isinstance(e, str) else e.get("emotion", "neutral")
            for e in (timeline if isinstance(timeline, list) else [])
        ]

        # 3. Speech rate: keep raw WPM for display, normalise to 0-100 for radar
        raw_wpm = float(_clean(results.get("speech_rate", 0) or 0))
        results["speech_rate_wpm"] = round(raw_wpm, 2)
        results["speech_rate"]     = round(min(raw_wpm / 1.6, 100.0), 2)

        # 4. Eye contact: clamp to 0-100
        eye = float(_clean(results.get("eye_contact_score", 0) or 0))
        results["eye_contact_score"] = round(min(max(eye, 0.0), 100.0), 2)
        results["avg_gaze_duration"] = float(_clean(results.get("avg_gaze_duration", 0) or 0))
        results["attention_score"]   = round(min(float(_clean(results.get("attention_score", 0) or 0)), 100.0), 2)

        # 5. Coerce all numeric fields to plain Python types
        for key in ("final_score", "grammar_score", "emotion_score",
                    "eye_contact_score", "keyword_score",
                    "speech_rate", "speech_rate_wpm", "filler_count",
                    "answer_score", "topic_score", "attention_score"):
            results[key] = _clean(results.get(key, 0))

        # 6. Persist to SQLite (attach video_path before saving)
        try:
            results["video_path"] = "sample.webm"
            row_id = _save_result(results)
            results["history_id"] = row_id
        except Exception as db_err:
            print(f"[db] failed to save result: {db_err}")

        return results

    except Exception as e:
        log.exception("[analyze] pipeline failed")
        return {"error": str(e)}


# ─────────────────────────────────────────
# /history  — GET all records
# ─────────────────────────────────────────
@app.get("/history")
def get_history():
    try:
        with _get_db() as conn:
            rows = conn.execute("""
                SELECT id, timestamp, final_score, grammar_score, emotion_score,
                       eye_contact_score, keyword_score, speech_rate,
                       speech_rate_wpm, filler_count
                FROM interview_history
                ORDER BY id DESC
            """).fetchall()
        return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────
# /history/{id}  — GET single record with timeline
# ─────────────────────────────────────────
@app.get("/history/{record_id}")
def get_history_record(record_id: int):
    try:
        with _get_db() as conn:
            row = conn.execute("""
                SELECT id, timestamp, final_score, grammar_score, emotion_score,
                       eye_contact_score, keyword_score, speech_rate,
                       speech_rate_wpm, filler_count, video_path, emotion_timeline
                FROM interview_history WHERE id = ?
            """, (record_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Record {record_id} not found")
        data = dict(row)
        # deserialise the JSON-encoded timeline back to a list
        try:
            data["emotion_timeline"] = json.loads(data["emotion_timeline"] or "[]")
        except Exception:
            data["emotion_timeline"] = []
        return data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────
# /history  — DELETE all records
# ─────────────────────────────────────────
@app.delete("/history")
def clear_history():
    try:
        with _get_db() as conn:
            conn.execute("DELETE FROM interview_history")
            conn.commit()
        return {"deleted": "all"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────
# /history/{id}  — DELETE single record
# ─────────────────────────────────────────
@app.delete("/history/{record_id}")
def delete_history_record(record_id: int):
    try:
        with _get_db() as conn:
            cur = conn.execute(
                "DELETE FROM interview_history WHERE id = ?", (record_id,)
            )
            conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Record {record_id} not found")
        return {"deleted": record_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────
# /llm-feedback  — Gemini
# ─────────────────────────────────────────
class ScoreData(BaseModel):
    final_score:       Optional[float] = 0.0
    grammar_score:     Optional[float] = 0.0
    emotion_score:     Optional[float] = 0.0
    eye_contact_score: Optional[float] = 0.0
    keyword_score:     Optional[float] = 0.0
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
- Emotion Score: {data.emotion_score}%
- Eye Contact Score: {data.eye_contact_score}%
- Keyword Relevance: {data.keyword_score}%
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
                "Maintain steady eye contact with the camera to project confidence.",
                "Structure every answer using the STAR method: Situation, Task, Action, Result.",
                "Replace filler words like 'um' and 'uh' with a deliberate, confident pause.",
            ]
        }
