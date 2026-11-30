"""Decode the audio stream directly, including WebM without duration headers."""

import subprocess
import imageio_ffmpeg


def extract_audio(video_path, output_path):
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-y",
               "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000",
               "-c:a", "pcm_s16le", str(output_path)]
    subprocess.run(command, check=True, capture_output=True)
