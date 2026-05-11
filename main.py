import logging
from grammar_analysis    import grammar_score
from video_processing    import extract_frames
from audio_extraction    import extract_audio
from speech_to_text      import transcribe_audio
from filler_detection    import count_filler_words
from emotion_detection   import analyze_emotions
from scoring             import (
    calculate_emotion_score, calculate_filler_score,
    final_score, communication_score, skill_rating,
)
from answer_analysis     import calculate_answer_similarity
from speech_analysis     import speech_rate
from keyword_analysis    import keyword_score
from eye_contact_analysis import eye_contact_score
from feedback_generator  import generate_feedback
from topic_analysis      import topic_relevance
from report_generator    import generate_interview_report

log = logging.getLogger(__name__)


def _build_confidence_heatmap(emotion_timeline: list, total_duration_s: float = 0) -> list:
    """
    Convert the per-frame emotion list into time-bucketed segments for the
    Confidence Heatmap chart.

    Each bucket covers ~5 seconds of the recording.  Returns a list of dicts:
      { "start": 0, "end": 5, "emotion": "neutral", "confidence": 72 }
    """
    if not emotion_timeline:
        return []

    # Confidence weights per emotion label
    _CONF = {"happy": 90, "neutral": 70, "sad": 30, "angry": 20, "surprised": 60}

    bucket_size = 5   # seconds per bucket
    fps         = 1   # frames per second (video_processing extracts 1 fps)
    frames_per_bucket = bucket_size * fps

    heatmap = []
    for i in range(0, len(emotion_timeline), frames_per_bucket):
        bucket = emotion_timeline[i : i + frames_per_bucket]
        # Most common emotion in this bucket
        dominant = max(set(bucket), key=bucket.count)
        avg_conf = round(sum(_CONF.get(e, 50) for e in bucket) / len(bucket), 1)
        heatmap.append({
            "start":      i // fps,
            "end":        (i + len(bucket)) // fps,
            "emotion":    dominant,
            "confidence": avg_conf,
        })

    return heatmap


def run_analysis():
    log.info("[main] starting analysis pipeline")

    # ── 1. Extract frames & audio ─────────────────────────────────────────
    extract_frames("sample.webm")
    extract_audio("sample.webm")

    # ── 2. Transcription ──────────────────────────────────────────────────
    text = transcribe_audio("output/audio.wav")
    log.info("[main] transcript length: %d chars", len(text))

    # ── 3. Text-based scores ──────────────────────────────────────────────
    keyword,  keyword_matches = keyword_score(text)
    grammar,  grammar_errors  = grammar_score(text)
    filler_count              = count_filler_words(text)
    comm_score                = communication_score(text)
    rate                      = speech_rate("output/audio.wav", text)
    topic_score               = topic_relevance(text, "Explain Python programming language")
    answer_score              = calculate_answer_similarity(
        text,
        "Python is a high-level programming language used for web development, "
        "data science, and automation.",
    )

    # ── 4. Vision-based scores ────────────────────────────────────────────
    emotion_counts, emotion_timeline = analyze_emotions()

    # eye_contact_score now returns 5 values
    eye_score, face_frames, total_frames, avg_gaze_sec, attention_score = eye_contact_score()

    # ── 5. Composite scores ───────────────────────────────────────────────
    emotion_score = calculate_emotion_score(emotion_counts)
    filler_score  = calculate_filler_score(filler_count, text)

    final = final_score(
        emotion_score  = emotion_score,
        filler_score   = filler_score,
        grammar_score  = grammar,
        eye_contact    = eye_score,
        keyword_score  = keyword,
        answer_score   = answer_score,
    )

    rating = skill_rating(final)

    # ── 6. Confidence heatmap ─────────────────────────────────────────────
    heatmap = _build_confidence_heatmap(emotion_timeline)

    # ── 7. Rule-based feedback ────────────────────────────────────────────
    feedback = []
    if filler_count > 5:
        feedback.append("Reduce filler words")
    if emotion_score < 50:
        feedback.append("Improve facial expressions")
    if answer_score < 60:
        feedback.append("Improve answer quality")
    if comm_score < 60:
        feedback.append("Improve communication clarity")
    if eye_score < 60:
        feedback.append("Maintain better eye contact with the camera")
    if not feedback:
        feedback.append("Excellent performance!")

    feedback_report = generate_feedback({
        "grammar_score":    grammar,
        "filler_count":     filler_count,
        "speech_rate":      rate,
        "eye_contact_score": eye_score,
        "answer_score":     answer_score,
    })

    report = generate_interview_report({
        "final_score":      final,
        "speech_rate":      rate,
        "grammar_score":    grammar,
        "eye_contact_score": eye_score,
        "answer_score":     answer_score,
        "filler_count":     filler_count,
        "topic_score":      topic_score,
    })

    log.info("[main] final_score=%.1f  rating=%s", final, rating["label"])

    return {
        # ── transcript ──────────────────────────────────────────────────
        "text":               text,
        # ── emotion ─────────────────────────────────────────────────────
        "emotions":           emotion_counts,
        "emotion_score":      emotion_score,
        "emotion_timeline":   emotion_timeline,
        "confidence_heatmap": heatmap,
        # ── eye contact ──────────────────────────────────────────────────
        "eye_contact_score":  eye_score,
        "avg_gaze_duration":  avg_gaze_sec,
        "attention_score":    attention_score,
        "face_frames":        face_frames,
        "total_frames":       total_frames,
        # ── speech ───────────────────────────────────────────────────────
        "speech_rate":        rate,
        "filler_count":       filler_count,
        "filler_score":       filler_score,
        # ── language ─────────────────────────────────────────────────────
        "grammar_score":      grammar,
        "grammar_errors":     grammar_errors,
        "keyword_score":      keyword,
        "keyword_matches":    keyword_matches,
        # ── answer quality ───────────────────────────────────────────────
        "answer_score":       answer_score,
        "communication_score": comm_score,
        "topic_score":        topic_score,
        # ── composite ────────────────────────────────────────────────────
        "final_score":        final,
        "skill_rating":       rating,
        # ── feedback ─────────────────────────────────────────────────────
        "feedback":           feedback,
        "ai_feedback":        feedback_report,
        "report":             report,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_analysis()
