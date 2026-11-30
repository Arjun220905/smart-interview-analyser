"""Optional Streamlit upload and recording interface."""

from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from main import run_analysis
from question_generator import generate_question
from webcam_recorder import record_interview

st.set_page_config(page_title="Smart Interview Analyzer", layout="wide")
st.title("Smart Interview Analyzer")
if st.button("Generate practice question"):
    st.session_state.question = generate_question()
question = st.text_input("Question answered (optional)", key="question")
upload = st.file_uploader("Upload a recording with audio", type=["mp4", "webm"])
if st.button("Record and analyze 30 seconds"):
    with st.spinner("Recording webcam and microphone…"), TemporaryDirectory() as directory:
        recording = record_interview(Path(directory) / "recording.mp4")
        st.session_state.result = run_analysis(recording, question)
if upload and st.button("Analyze recording"):
    with st.spinner("Analyzing recording"), TemporaryDirectory() as directory:
        recording = Path(directory) / ("recording" + Path(upload.name).suffix.lower())
        recording.write_bytes(upload.getvalue())
        st.session_state.result = run_analysis(recording, question)
if "result" in st.session_state:
    result = st.session_state.result
    st.metric("Practice score", result["final_score"])
    st.metric("Grammar", result["grammar_score"])
    st.metric("Speech rate (words per minute)", result["speech_rate_wpm"])
    st.metric("Filler words", result["filler_count"])
    if "topic_score" in result:
        st.metric("Question similarity", result["topic_score"])
    st.write(f"Face detected in {result['face_frames']} of {result['total_frames']} sampled frames.")
    st.subheader("Transcript")
    st.write(result["text"])
    for line in result["ai_feedback"]:
        st.write(line)
