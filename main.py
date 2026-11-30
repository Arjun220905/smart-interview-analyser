from pathlib import Path
from tempfile import TemporaryDirectory

from audio_extraction import extract_audio
from filler_detection import count_filler_words
from grammar_analysis import grammar_score
from scoring import calculate_filler_score, skill_rating
from speech_analysis import speech_rate
from speech_to_text import transcribe_audio
from topic_analysis import topic_relevance
from video_processing import face_visibility


def run_analysis(video_path, question=None):
    with TemporaryDirectory(prefix="interview-audio-") as directory:
        audio = Path(directory) / "audio.wav"
        extract_audio(video_path, audio)
        text = transcribe_audio(str(audio)).strip()
        rate = speech_rate(str(audio), text)

    grammar, errors = grammar_score(text) if text else (0, 0)
    fillers = count_filler_words(text)
    filler_score = calculate_filler_score(fillers, text)
    final = round((grammar + filler_score) / 2, 2)
    result = {
        "text": text, "grammar_score": grammar, "grammar_errors": errors,
        "speech_rate_wpm": rate, "speech_rate": min(round(rate / 1.6, 2), 100),
        "filler_count": fillers, "filler_score": filler_score,
        "final_score": final, "skill_rating": skill_rating(final),
        **face_visibility(video_path),
    }
    if question and question.strip():
        result["question"] = question.strip()
        if text:
            result["topic_score"] = max(0, min(100, topic_relevance(text, result["question"])))
    feedback = []
    if not text:
        feedback.append("No speech was transcribed. Check the microphone and try again.")
    if errors:
        feedback.append("Read the transcript aloud and check sentence boundaries.")
    if fillers:
        feedback.append(f"The transcript contains {fillers} filler words. Try pausing between ideas.")
    result["ai_feedback"] = feedback or ["Listen back and check whether your example answers the question."]
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("recording")
    parser.add_argument("--question")
    args = parser.parse_args()
    print(run_analysis(args.recording, args.question))
