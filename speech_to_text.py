import whisper


def transcribe_audio(audio_path):
    model = whisper.load_model("base")
    return model.transcribe(audio_path)["text"]
