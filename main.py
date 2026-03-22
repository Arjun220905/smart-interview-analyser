from grammar_analysis import grammar_score
from video_processing import extract_frames
from audio_extraction import extract_audio
from speech_to_text import transcribe_audio
from filler_detection import count_filler_words
from emotion_detection import analyze_emotions
from scoring import calculate_emotion_score, calculate_filler_score, final_score
from answer_analysis import calculate_answer_similarity
from scoring import communication_score
from speech_analysis import speech_rate


def run_analysis():
    # Step 1: Extract frames
    extract_frames("sample.mp4")

    # Step 2: Extract audio
    extract_audio("sample.mp4")

    # Step 3: Speech to text
    text = transcribe_audio("output/audio.wav")

    grammar, grammar_errors = grammar_score(text)

    # Step 4: Filler detection
    filler_count = count_filler_words(text)

    # Step 5: Emotion detection
    emotions = analyze_emotions()

    # Step 6: Scores
    emotion_score = calculate_emotion_score(emotions)
    filler_score = calculate_filler_score(filler_count, text)

    answer_score = calculate_answer_similarity(
        text,
        "Python is a high-level programming language used for web development, data science, and automation."
    )

    comm_score = communication_score(text)

    rate = speech_rate("output/audio.wav", text)

    feedback = []

    if filler_count > 5:
        feedback.append("Reduce filler words")

    if emotion_score < 50:
        feedback.append("Improve facial expressions")

    if answer_score < 60:
        feedback.append("Improve answer quality")

    if comm_score < 60:
        feedback.append("Improve communication clarity")

    if not feedback:
        feedback.append("Excellent performance!")

    final = final_score(emotion_score, filler_score)

    return {
    "text": text,
    "filler_count": filler_count,
    "emotions": emotions,
    "emotion_score": emotion_score,
    "filler_score": filler_score,
    "answer_score": answer_score,
    "communication_score": comm_score,
    "speech_rate": rate,
    "grammar_score": grammar,
    "grammar_errors": grammar_errors,
    "final_score": final,
    "feedback": feedback
}

if __name__ == "__main__":
    run_analysis()
