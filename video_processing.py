"""Sample one frame per second and report frontal-face detections."""

import math
import cv2


def face_visibility(video_path):
    detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if detector.empty():
        raise RuntimeError("OpenCV face detector unavailable")
    cap = cv2.VideoCapture(str(video_path))
    timeline = []
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or fps <= 0:
            raise ValueError("Unable to read video frame rate")
        index = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if index >= round(len(timeline) * fps):
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
                timeline.append(bool(len(faces)))
            index += 1
    finally:
        cap.release()
    if not timeline:
        raise ValueError("No video frames available")
    return {
        "visibility_timeline": timeline,
        "face_frames": sum(timeline),
        "total_frames": len(timeline),
        "face_visibility": round(100 * sum(timeline) / len(timeline), 2),
    }
