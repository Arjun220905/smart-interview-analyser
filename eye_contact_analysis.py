"""
eye_contact_analysis.py

Detects face presence per frame and derives three eye-contact metrics:
  - eye_contact_score   : % of frames where a face is visible (0-100)
  - avg_gaze_duration   : average length of consecutive face-present runs (seconds)
  - attention_score     : composite score weighting both metrics (0-100)

Uses the Haar cascade already bundled with OpenCV — no extra dependencies.
"""

import cv2
import os
import logging

log = logging.getLogger(__name__)

# Assume 1 frame per second (video_processing.py extracts 1 frame/sec)
_FRAME_RATE = 1


def eye_contact_score(frames_folder: str = "frames"):
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

    files = sorted([
        f for f in os.listdir(frames_folder)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    ])

    if not files:
        log.warning("[eye_contact] no frames found in %s", frames_folder)
        return 0.0, 0, 0, 0.0, 0.0

    face_present = []   # True/False per frame

    for fname in files:
        img_path = os.path.join(frames_folder, fname)
        img = cv2.imread(img_path)
        if img is None:
            face_present.append(False)
            continue

        gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.3, minNeighbors=5)
        face_present.append(len(faces) > 0)

    total_frames = len(face_present)
    face_frames  = sum(face_present)

    # ── Eye contact percentage ────────────────────────────────────────────
    eye_pct = round((face_frames / total_frames) * 100, 2) if total_frames else 0.0

    # ── Average gaze duration (consecutive face-present runs) ─────────────
    runs, run_len = [], 0
    for present in face_present:
        if present:
            run_len += 1
        else:
            if run_len:
                runs.append(run_len)
            run_len = 0
    if run_len:
        runs.append(run_len)

    # Convert frame counts → seconds using assumed frame rate
    avg_gaze_sec = round(sum(runs) / len(runs) / _FRAME_RATE, 2) if runs else 0.0

    # ── Attention score: 70 % eye-contact + 30 % gaze-duration bonus ──────
    # Gaze duration bonus: 5 s continuous = full bonus (capped at 100)
    gaze_bonus   = min(avg_gaze_sec / 5.0, 1.0) * 100
    attention    = round(0.70 * eye_pct + 0.30 * gaze_bonus, 2)

    log.info(
        "[eye_contact] frames=%d  face=%d  eye_pct=%.1f  avg_gaze=%.1fs  attention=%.1f",
        total_frames, face_frames, eye_pct, avg_gaze_sec, attention,
    )

    return eye_pct, face_frames, total_frames, avg_gaze_sec, attention
