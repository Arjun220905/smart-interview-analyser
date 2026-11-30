"""Capture a short recording with the local webcam and microphone for Streamlit."""

from pathlib import Path
import subprocess
import time
import wave

import cv2
import imageio_ffmpeg


def record_interview(filename, duration=30):
    import sounddevice as sd

    filename = Path(filename)
    camera = cv2.VideoCapture(0)
    writer = None
    try:
        ok, frame = camera.read()
        if not ok:
            raise RuntimeError("Unable to open the webcam")
        height, width = frame.shape[:2]
        silent_path = filename.with_name("silent.mp4")
        wav_path = filename.with_name("microphone.wav")
        writer = cv2.VideoWriter(str(silent_path), cv2.VideoWriter_fourcc(*"mp4v"),
                                 20, (width, height))
        if not writer.isOpened():
            raise RuntimeError("Unable to start video recording")
        count = 0
        with wave.open(str(wav_path), "wb") as audio:
            audio.setparams((1, 2, 16000, 0, "NONE", ""))
            def capture(data, frames, timing, status):
                audio.writeframesraw(bytes(data))
            with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16", callback=capture):
                start = time.monotonic()
                while time.monotonic() - start < duration:
                    ok, frame = camera.read()
                    if not ok:
                        break
                    writer.write(frame)
                    count += 1
                elapsed = time.monotonic() - start
        if not count:
            raise RuntimeError("No webcam frames captured")
    finally:
        camera.release()
        if writer is not None:
            writer.release()
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error",
                    "-itsscale", str(elapsed * 20 / count), "-i", str(silent_path),
                    "-i", str(wav_path), "-c:v", "copy", "-c:a", "aac", "-shortest",
                    str(filename)], check=True)
    return filename
