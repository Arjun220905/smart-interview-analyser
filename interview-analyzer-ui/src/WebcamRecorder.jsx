/**
 * WebcamRecorder.jsx
 *
 * Records webcam + microphone using the browser MediaRecorder API and
 * sends the resulting WebM blob to the FastAPI /analyze endpoint.
 *
 * Key reliability fixes vs the previous version
 * ──────────────────────────────────────────────
 * 1. recorder.stop() triggers one final ondataavailable event before onstop
 *    fires.  We must NOT build the blob inside onstop directly — instead we
 *    call requestData() just before stop() to flush any buffered data, then
 *    wait for that last chunk inside onstop before assembling the blob.
 *
 * 2. All MediaRecorder state lives in refs so recording operations never
 *    cause re-renders of the parent component.
 *
 * 3. The video preview element's srcObject is set via ref (not state) so
 *    the <video> element is never unmounted/remounted during recording.
 */

import { useRef, useState, useEffect, useCallback, useImperativeHandle, forwardRef } from "react";

const API = "http://127.0.0.1:8000";

const WebcamRecorder = forwardRef(function WebcamRecorder({ question, onAnalysisComplete, onNavigateToAnalytics }, ref) {
  // ── UI state — only values that must trigger a re-render ───────────────
  const [isRecording, setIsRecording] = useState(false);
  const [recSeconds,  setRecSeconds]  = useState(0);
  // idle | recording | uploading | done | error
  const [status,   setStatus]   = useState("idle");
  const [errorMsg, setErrorMsg] = useState("");

  // ── Refs — mutations here never cause re-renders ───────────────────────
  const videoRef    = useRef(null); // <video> live preview element
  const streamRef   = useRef(null); // MediaStream from getUserMedia
  const recorderRef = useRef(null); // MediaRecorder instance
  const chunksRef   = useRef([]);   // Blob chunks collected during recording
  const timerRef    = useRef(null); // setInterval handle for elapsed counter

  // ── Acquire camera + mic on mount; release on unmount ─────────────────
  useEffect(() => {
    let active = true;

    navigator.mediaDevices
      .getUserMedia({ video: true, audio: true })
      .then((stream) => {
        if (!active) { stream.getTracks().forEach(t => t.stop()); return; }
        streamRef.current = stream;
        // Assign directly to the DOM element — no React state involved
        if (videoRef.current) videoRef.current.srcObject = stream;
      })
      .catch((err) => {
        if (!active) return;
        setStatus("error");
        setErrorMsg(`Camera access denied: ${err.message}`);
      });

    return () => {
      active = false;
      streamRef.current?.getTracks().forEach(t => t.stop());
      clearInterval(timerRef.current);
    };
  }, []);

  // ── Upload blob to /analyze ────────────────────────────────────────────
  const uploadBlob = useCallback(async (blob, mimeType, recordedQuestion) => {
    console.log("[WebcamRecorder] uploading blob:", blob.size, "bytes, type:", mimeType);

    if (blob.size === 0) {
      setStatus("error");
      setErrorMsg("Recording produced an empty file. Please try again.");
      return;
    }

    setStatus("uploading");

    const formData = new FormData();
    // Filename must end in .webm so the backend saves it with the right
    // extension and ffmpeg uses the correct demuxer.
    formData.append("file", blob, "practice.webm");
    if (recordedQuestion) formData.append("question", recordedQuestion);

    try {
      const res = await fetch(`${API}/analyze`, { method: "POST", body: formData });

      if (!res.ok) {
        const text = await res.text().catch(() => "");
        throw new Error(`Server ${res.status}: ${text.slice(0, 200)}`);
      }

      const data = await res.json();
      if (data.error) throw new Error(data.error);

      console.log("[WebcamRecorder] analysis complete:", data);
      setStatus("done");
      onAnalysisComplete?.(data);
      onNavigateToAnalytics?.();
    } catch (err) {
      console.error("[WebcamRecorder] upload error:", err);
      setStatus("error");
      setErrorMsg(`Analysis failed: ${err.message}`);
    }
  }, [onAnalysisComplete, onNavigateToAnalytics]);

  // ── Start recording ────────────────────────────────────────────────────
  const startRecording = useCallback(() => {
    const stream = streamRef.current;
    if (!stream) {
      setStatus("error");
      setErrorMsg("Camera stream not available. Please allow camera access and refresh.");
      return;
    }

    chunksRef.current = [];

    // Select the best MIME type the browser supports
    const mimeType = [
      "video/webm;codecs=vp9,opus",
      "video/webm;codecs=vp8,opus",
      "video/webm",
    ].find(t => MediaRecorder.isTypeSupported(t)) ?? "video/webm";

    console.log("[WebcamRecorder] starting with mimeType:", mimeType);

    const recorder = new MediaRecorder(stream, { mimeType });
    recorderRef.current = recorder;

    // Collect every data chunk — including the final one triggered by stop()
    recorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) {
        chunksRef.current.push(e.data);
        console.log("[WebcamRecorder] chunk received:", e.data.size, "bytes  total chunks:", chunksRef.current.length);
      }
    };

    // onstop fires AFTER the final ondataavailable — safe to build blob here
    recorder.onstop = () => {
      clearInterval(timerRef.current);
      setIsRecording(false);

      const blob = new Blob(chunksRef.current, { type: mimeType });
      console.log("[WebcamRecorder] recording stopped. blob size:", blob.size, "bytes");
      uploadBlob(blob, mimeType, question);
    };

    recorder.onerror = (e) => {
      console.error("[WebcamRecorder] MediaRecorder error:", e.error);
      clearInterval(timerRef.current);
      setIsRecording(false);
      setStatus("error");
      setErrorMsg(`Recording error: ${e.error?.message ?? "unknown"}`);
    };

    // timeslice=1000: request a data chunk every second.
    // Using 1 s (not 250 ms) reduces chunk overhead while still ensuring
    // data is flushed regularly.  The final chunk is always delivered by
    // the implicit requestData() call that stop() triggers internally.
    recorder.start(1000);

    setIsRecording(true);
    setStatus("recording");
    setRecSeconds(0);

    timerRef.current = setInterval(() => setRecSeconds(s => s + 1), 1000);
  }, [uploadBlob, question]);

  // ── Stop recording ─────────────────────────────────────────────────────
  const stopRecording = useCallback(() => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state === "inactive") return;

    // requestData() flushes any buffered data as a final ondataavailable
    // event BEFORE stop() fires onstop.  This guarantees no data is lost.
    if (recorder.state === "recording") {
      recorder.requestData();
    }
    recorder.stop();
  }, []);

  // ── Expose imperative handle ─────────────────────────────────────────
  useImperativeHandle(ref, () => ({
    startRecording,
    stopRecording,
    isRecording: () => isRecording,
  }), [startRecording, stopRecording, isRecording]);

  // ── Format elapsed seconds as MM:SS ───────────────────────────────────
  const fmtTime = (s) =>
    `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

  // ── Render ─────────────────────────────────────────────────────────────
  return (
    <div className="dashboard-card flex flex-col gap-4">
      <h3 className="section-title mb-0">Live Preview</h3>

      {/* Recording timer — shown above the webcam when recording is active */}
      {isRecording && (
        <div className="flex items-center justify-center gap-3 py-2 px-4
                        rounded-lg bg-red-500/10 border border-red-500/30">
          <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
          <span className="text-red-400 font-mono text-2xl font-bold tabular-nums tracking-widest">
            {fmtTime(recSeconds)}
          </span>
          <span className="text-red-400/70 text-xs font-medium uppercase tracking-wide">Recording</span>
        </div>
      )}

      {/* Webcam preview — srcObject is set via ref, element is never remounted */}
      <div className="relative rounded-lg overflow-hidden bg-black">
        <video
          ref={videoRef}
          autoPlay
          muted       /* muted prevents echo; audio IS captured by MediaRecorder */
          playsInline
          className="w-full rounded-lg"
          style={{ maxHeight: "280px", objectFit: "cover" }}
        />

        {/* Recording overlay badge */}
        {isRecording && (
          <div className="absolute top-3 left-3 flex items-center gap-2
                          bg-black/70 px-3 py-1 rounded-full">
            <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
            <span className="text-white text-xs font-mono font-semibold">
              REC {fmtTime(recSeconds)}
            </span>
          </div>
        )}
      </div>

      {/* Controls */}
      <div className="flex items-center gap-3 flex-wrap">
        {!isRecording ? (
          <button
            onClick={startRecording}
            disabled={status === "uploading"}
            className="primary-btn text-sm flex items-center gap-2 disabled:opacity-40"
          >
            <span className="w-2.5 h-2.5 rounded-full bg-red-400 inline-block" />
            Start Recording
          </button>
        ) : (
          <button
            onClick={stopRecording}
            className="secondary-btn text-sm flex items-center gap-2"
          >
            <span className="w-2.5 h-2.5 rounded bg-white inline-block" />
            Stop &amp; Analyze
          </button>
        )}

        {status === "uploading" && (
          <span className="text-blue-300 text-xs animate-pulse">
            Uploading and analyzing…
          </span>
        )}
        {status === "done" && (
          <span className="text-green-400 text-xs">
            Analysis complete — check the Analytics tab
          </span>
        )}
        {status === "error" && (
          <span className="text-red-400 text-xs">{errorMsg}</span>
        )}
      </div>

      <p className="text-slate-500 text-xs">
        Recording is sent to the analyzer automatically when you stop.
        Results will appear on the Analytics tab.
      </p>
    </div>
  );
});

export default WebcamRecorder;
