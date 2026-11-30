# Smart Interview Analyser

Record an answer to a practice question, read the transcript, and replay the session alongside a second-by-second camera-framing timeline. The React interface also accepts existing MP4 and WebM recordings.

![Practice screen with a practice question, recording controls, and webcam preview pane](docs/practice.png)

## Try a session

Use Python 3.11, Java 17 or later for LanguageTool, ffmpeg on your PATH for Whisper, and Node.js 22.12 or later. Run these commands from the repository root.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn api:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the web interface.

```sh
cd interview-analyzer-ui
npm ci --legacy-peer-deps
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the practice interface](http://127.0.0.1:5173), choose **Practice**, generate a question and enable the camera and microphone. Choose **Analytics** to upload existing footage. The first analysis downloads the speech and grammar models. The first question comparison also downloads the sentence embedding model.

For optional Gemini questions, tips and written feedback, set `GEMINI_API_KEY` in the API process environment. Override the model with `GEMINI_MODEL` if needed. The UI requests written feedback after analysis, sending the transcript and speech metrics to Gemini when a key is configured. The local coach, built-in fallback question and recording analysis run without a key.

## Reading the results

| Measure | How it is calculated |
| --- | --- |
| Speech rate | Words in the Whisper transcript divided by audio duration in minutes |
| Grammar | LanguageTool matches per transcript word, converted to a 0–100 score |
| Filler score | Frequency of the tracked filler words in the transcript |
| Practice score | Equal-weight average of grammar and filler scores |
| Question similarity | Embedding similarity between the transcript and the question captured when recording began. Shown when both are available |
| Face visibility | Percentage of sampled frames in which OpenCV detects a frontal face. One sample is taken per second. Lighting and face angle affect detection |

Similarity measures how closely the topics match. Answer correctness requires a reference answer or a human review. Face visibility describes framing and has zero weight in the practice score.

## Recordings and history

This is a **single-user, loopback-only application**. All sessions belong to the local installation. The API accepts the documented local browser origins. It has no accounts or multi-user access controls.

Each successful upload keeps its own recording under `recordings/` and its own SQLite history row in `interviews.db`. Frames are processed in memory and the temporary WAV is removed after transcription. Replay serves only generated recording filenames. Deleting a history row through the API also deletes its video. The browser keeps a local copy of analysis history. Earlier sessions retain their original scores and may lack a replay or visibility timeline.

Interactive endpoint documentation is available at [the local API docs](http://127.0.0.1:8000/docs). Uploads use multipart `POST /analyze` with `file` and an optional `question`.

## Other entry points

```sh
python main.py sample.webm --question "Tell me about yourself."
```

For the optional Streamlit interface, install `streamlit` and `sounddevice`, then run `streamlit run app.py`. Its recorder uses the host machine’s webcam and microphone. The React practice screen uses the browser’s devices.

## Checks

```sh
python -m unittest -v
(cd interview-analyzer-ui && npm run lint && npm run build)
```
