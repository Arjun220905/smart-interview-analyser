import cv2
import os

def analyze_emotions(frames_folder="frames"):
    """
    Returns:
        emotion_counts  – dict  e.g. {"happy": 10, "neutral": 30, "sad": 5}
        emotion_timeline – list of str e.g. ["neutral", "happy", ...]
    """
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

    emotion_counts = {"happy": 0, "neutral": 0, "sad": 0, "angry": 0, "surprised": 0}
    emotion_timeline = []

    files = sorted([
        f for f in os.listdir(frames_folder)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    ])

    for file in files:
        img_path = os.path.join(frames_folder, file)
        img = cv2.imread(img_path)
        if img is None:
            continue

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        # Without a deep-learning emotion model we approximate:
        # face detected → neutral, no face → sad (looking away)
        if len(faces) > 0:
            emotion = "neutral"
        else:
            emotion = "sad"

        emotion_counts[emotion] = emotion_counts.get(emotion, 0) + 1
        emotion_timeline.append(emotion)

    # Remove zero-count emotions so pie chart stays clean
    emotion_counts = {k: v for k, v in emotion_counts.items() if v > 0}

    return emotion_counts, emotion_timeline