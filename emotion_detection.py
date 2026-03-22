from deepface import DeepFace
import os
from collections import Counter

def analyze_emotions(frames_folder="frames"):
    emotions = []

    for file in os.listdir(frames_folder):
        img_path = os.path.join(frames_folder, file)

        try:
            result = DeepFace.analyze(
                img_path,
                actions=['emotion'],
                enforce_detection=False
            )
            emotions.append(result[0]['dominant_emotion'])
        except:
            continue

    # Count emotions
    emotion_counts = Counter(emotions)

    print("\nEmotion Summary:")
    print(emotion_counts)

    return emotion_counts


if __name__ == "__main__":
    analyze_emotions()