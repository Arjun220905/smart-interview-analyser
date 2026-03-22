import streamlit as st
from main import run_analysis
import matplotlib.pyplot as plt

st.title("🎯 Smart Interview Analyzer")

uploaded_file = st.file_uploader("Upload Video", type=["mp4"])

if uploaded_file:
    with open("sample.mp4", "wb") as f:
        f.write(uploaded_file.read())

    st.success("Video uploaded successfully!")

    if st.button("🚀 Analyze Interview"):
        with st.spinner("Analyzing..."):
            results = run_analysis()

        st.success("Analysis Complete!")

        # ✅ ALL RESULTS MUST BE INSIDE THIS BLOCK

        st.subheader("📊 Final Score")
        st.metric("Confidence Score", results["final_score"])

        st.subheader("🧠 Answer Accuracy")
        st.metric("Answer Score", results["answer_score"])

        st.subheader("🗣 Communication Score")
        st.metric("Communication", results["communication_score"])

        st.subheader("⚡ Speech Rate")
        st.metric("Words per Minute", results["speech_rate"])

        st.subheader("📝 Transcript")
        st.write(results["text"])

        st.subheader("🚫 Filler Words")
        st.write(results["filler_count"])

        st.subheader("😄 Emotions")
        st.write(results["emotions"])

        # 📊 Pie Chart
        st.subheader("📊 Emotion Distribution")
        emotions = results["emotions"]

        labels = list(emotions.keys())
        values = list(emotions.values())

        fig, ax = plt.subplots()
        ax.pie(values, labels=labels, autopct='%1.1f%%')

        st.pyplot(fig)

        # 💡 Feedback
        st.subheader("💡 Feedback")
        for f in results["feedback"]:
            st.write(f"• {f}")

        st.subheader("✍️ Grammar Analysis")
        st.metric("Grammar Score", results["grammar_score"])
        st.write("Grammar Errors:", results["grammar_errors"])