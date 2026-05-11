/**
 * AIInterviewer.jsx
 *
 * Displays an animated AI interviewer avatar that reads the question aloud
 * via the browser SpeechSynthesis API, shows a countdown timer, and
 * coordinates with WebcamRecorder (via its forwarded ref) to auto-stop
 * recording when time runs out.
 *
 * Props
 * ─────
 *   question      – { question, tip, time_limit } object (or null)
 *   recorderRef   – ref forwarded to <WebcamRecorder> (exposes startRecording / stopRecording)
 *   difficulty    – "easy" | "medium" | "hard"  (for badge colour)
 *   category      – string (for badge label)
 */

import { useState, useEffect, useRef, useCallback } from "react";

// ── Difficulty badge colours ───────────────────────────────────────────────
const DIFF_STYLE = {
  easy:   "bg-green-500/20 text-green-400 border-green-500/30",
  medium: "bg-yellow-500/20 text-yellow-400 border-yellow-500/30",
  hard:   "bg-red-500/20 text-red-400 border-red-500/30",
};

// ── Timer colour thresholds ────────────────────────────────────────────────
function timerColor(t) {
  if (t > 30) return "#22c55e";
  if (t > 10) return "#eab308";
  return "#ef4444";
}

// ── SVG ring progress (r=40 → circumference ≈ 251) ────────────────────────
const CIRC = 2 * Math.PI * 40; // ≈ 251.3

function RingTimer({ timeLeft, total }) {
  const pct    = total > 0 ? timeLeft / total : 0;
  const offset = CIRC * (1 - pct);
  const color  = timerColor(timeLeft);

  return (
    <svg width="100" height="100" viewBox="0 0 100 100" className="rotate-[-90deg]">
      {/* track */}
      <circle cx="50" cy="50" r="40" fill="none" stroke="rgba(255,255,255,0.07)" strokeWidth="7" />
      {/* progress */}
      <circle
        cx="50" cy="50" r="40"
        fill="none"
        stroke={color}
        strokeWidth="7"
        strokeLinecap="round"
        strokeDasharray={CIRC}
        strokeDashoffset={offset}
        style={{ transition: "stroke-dashoffset 0.9s linear, stroke 0.4s" }}
      />
    </svg>
  );
}

// ── Animated avatar ────────────────────────────────────────────────────────
function Avatar({ speaking }) {
  return (
    <div className="relative flex items-center justify-center w-20 h-20 flex-shrink-0">
      {/* outer pulse ring — only while speaking */}
      {speaking && (
        <span className="absolute inset-0 rounded-full bg-blue-500/20 animate-ping" />
      )}
      {/* second ring */}
      <span
        className="absolute inset-1 rounded-full border-2 border-blue-500/40"
        style={{ animation: speaking ? "spin 6s linear infinite" : "none" }}
      />
      {/* avatar circle */}
      <div className="relative w-16 h-16 rounded-full bg-gradient-to-br from-blue-600 to-violet-600
                      flex items-center justify-center shadow-lg shadow-blue-900/40">
        <svg viewBox="0 0 24 24" fill="none" className="w-8 h-8 text-white" stroke="currentColor" strokeWidth="1.5">
          <path strokeLinecap="round" strokeLinejoin="round"
            d="M9.75 3.104v5.714a2.25 2.25 0 01-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 014.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15M14.25 3.104c.251.023.501.05.75.082M19.8 15l-1.57.393A9.065 9.065 0 0112 15a9.065 9.065 0 00-6.23-.607L5 14.5m14.8.5l.39 1.561a2.25 2.25 0 01-2.186 2.814H5.996a2.25 2.25 0 01-2.186-2.814L4.2 15" />
        </svg>
      </div>
    </div>
  );
}

// ── Main component ─────────────────────────────────────────────────────────
export default function AIInterviewer({ question, recorderRef, difficulty = "medium", category = "behavioral" }) {
  const [voiceOn,     setVoiceOn]     = useState(true);
  const [speaking,    setSpeaking]    = useState(false);
  const [phase,       setPhase]       = useState("idle"); // idle | ready | answering | done
  const [timeLeft,    setTimeLeft]    = useState(0);
  const [totalTime,   setTotalTime]   = useState(0);

  const countdownRef = useRef(null);

  // ── Cancel any ongoing speech ────────────────────────────────────────
  const cancelSpeech = useCallback(() => {
    if (window.speechSynthesis.speaking) window.speechSynthesis.cancel();
    setSpeaking(false);
  }, []);

  // ── Speak a text string ──────────────────────────────────────────────
  const speak = useCallback((text) => {
    cancelSpeech();
    if (!voiceOn || !text) return;

    const utter = new SpeechSynthesisUtterance(text);
    utter.rate  = 0.95;
    utter.pitch = 1;
    utter.onstart = () => setSpeaking(true);
    utter.onend   = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utter);
  }, [voiceOn, cancelSpeech]);

  // ── Auto-speak when a new question arrives ───────────────────────────
  useEffect(() => {
    if (!question) return;
    setPhase("ready");
    clearInterval(countdownRef.current);
    setTimeLeft(question.time_limit ?? 60);
    setTotalTime(question.time_limit ?? 60);
    speak(question.question);
  }, [question]); // eslint-disable-line react-hooks/exhaustive-deps
  // (speak is stable; omitting it avoids re-triggering on voiceOn toggle)

  // ── Cleanup speech on unmount ────────────────────────────────────────
  useEffect(() => () => cancelSpeech(), [cancelSpeech]);

  // ── Keyboard shortcut: R → replay question ───────────────────────────
  useEffect(() => {
    const handler = (e) => {
      if (e.key === "r" || e.key === "R") {
        // Don't fire when typing in an input / textarea
        if (["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
        if (question) speak(question.question);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [question, speak]);

  // ── Start answering: begin countdown + start recorder ───────────────
  const startAnswering = useCallback(() => {
    if (!question) return;
    cancelSpeech();
    setPhase("answering");

    const limit = question.time_limit ?? 60;
    setTimeLeft(limit);
    setTotalTime(limit);

    recorderRef?.current?.startRecording();

    clearInterval(countdownRef.current);
    countdownRef.current = setInterval(() => {
      setTimeLeft(prev => {
        if (prev <= 1) {
          clearInterval(countdownRef.current);
          setPhase("done");
          recorderRef?.current?.stopRecording();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
  }, [question, cancelSpeech, recorderRef]);

  // ── Stop early ───────────────────────────────────────────────────────
  const stopAnswering = useCallback(() => {
    clearInterval(countdownRef.current);
    setPhase("done");
    recorderRef?.current?.stopRecording();
  }, [recorderRef]);

  // ── Cleanup interval on unmount ──────────────────────────────────────
  useEffect(() => () => clearInterval(countdownRef.current), []);

  const fmtTime = (s) =>
    `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

  // ── Empty state ──────────────────────────────────────────────────────
  if (!question) {
    return (
      <div className="dashboard-card flex flex-col items-center justify-center gap-4 py-12 border border-dashed border-white/10 text-center">
        <Avatar speaking={false} />
        <p className="text-slate-400 text-sm">Generate a question to meet your AI Interviewer</p>
      </div>
    );
  }

  return (
    <div className="dashboard-card flex flex-col gap-5 border border-blue-500/20">

      {/* ── Header row: avatar + name + voice toggle ── */}
      <div className="flex items-center gap-4">
        <Avatar speaking={speaking} />

        <div className="flex-1 min-w-0">
          <p className="text-white font-semibold text-sm">AI Interviewer</p>
          <p className="text-slate-400 text-xs mt-0.5">
            {speaking ? "Speaking…" : phase === "answering" ? "Listening to your answer" : "Ready"}
          </p>
        </div>

        {/* Voice toggle */}
        <button
          onClick={() => { setVoiceOn(v => !v); if (speaking) cancelSpeech(); }}
          title={voiceOn ? "Mute voice" : "Unmute voice"}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-all
            ${voiceOn
              ? "bg-blue-500/15 border-blue-500/30 text-blue-300 hover:bg-blue-500/25"
              : "bg-white/5 border-white/10 text-slate-500 hover:bg-white/10"}`}
        >
          {voiceOn ? (
            <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M9.383 3.076A1 1 0 0110 4v12a1 1 0 01-1.707.707L4.586 13H2a1 1 0 01-1-1V8a1 1 0 011-1h2.586l3.707-3.707a1 1 0 011.09-.217zM14.657 2.929a1 1 0 011.414 0A9.972 9.972 0 0119 10a9.972 9.972 0 01-2.929 7.071 1 1 0 01-1.414-1.414A7.971 7.971 0 0017 10c0-2.21-.894-4.208-2.343-5.657a1 1 0 010-1.414zm-2.829 2.828a1 1 0 011.415 0A5.983 5.983 0 0115 10a5.984 5.984 0 01-1.757 4.243 1 1 0 01-1.415-1.415A3.984 3.984 0 0013 10a3.983 3.983 0 00-1.172-2.828 1 1 0 010-1.415z" clipRule="evenodd" />
            </svg>
          ) : (
            <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M9.383 3.076A1 1 0 0110 4v12a1 1 0 01-1.707.707L4.586 13H2a1 1 0 01-1-1V8a1 1 0 011-1h2.586l3.707-3.707a1 1 0 011.09-.217zM12.293 7.293a1 1 0 011.414 0L15 8.586l1.293-1.293a1 1 0 111.414 1.414L16.414 10l1.293 1.293a1 1 0 01-1.414 1.414L15 11.414l-1.293 1.293a1 1 0 01-1.414-1.414L13.586 10l-1.293-1.293a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
          )}
          {voiceOn ? "Voice On" : "Muted"}
        </button>
      </div>

      {/* ── Difficulty / category badges ── */}
      <div className="flex items-center gap-2">
        <span className={`text-xs px-2.5 py-1 rounded-full font-semibold border ${DIFF_STYLE[difficulty] ?? DIFF_STYLE.medium}`}>
          {difficulty.toUpperCase()}
        </span>
        <span className="text-xs px-2.5 py-1 rounded-full font-semibold border bg-violet-500/15 text-violet-300 border-violet-500/30">
          {category.toUpperCase()}
        </span>
      </div>

      {/* ── Question text ── */}
      <div className="bg-white/[0.04] border border-white/[0.07] rounded-xl px-4 py-4">
        <p className="text-white text-sm font-medium leading-relaxed">
          {question.question}
        </p>
      </div>

      {/* ── Tip ── */}
      <div className="flex items-start gap-2 bg-blue-500/[0.08] border border-blue-500/20 rounded-xl px-4 py-3">
        <span className="text-blue-400 mt-0.5 flex-shrink-0">💡</span>
        <p className="text-blue-300 text-xs leading-relaxed">
          <strong>Tip:</strong> {question.tip}
        </p>
      </div>

      {/* ── Timer ring + countdown (only while answering) ── */}
      {phase === "answering" && (
        <div className="flex items-center gap-5 py-2">
          <div className="relative flex items-center justify-center">
            <RingTimer timeLeft={timeLeft} total={totalTime} />
            <div className="absolute flex flex-col items-center">
              <span className="text-xl font-bold tabular-nums" style={{ color: timerColor(timeLeft) }}>
                {fmtTime(timeLeft)}
              </span>
              <span className="text-[10px] text-slate-500 uppercase tracking-wide">left</span>
            </div>
          </div>
          <div className="flex flex-col gap-1">
            <p className="text-white text-sm font-medium">Recording in progress</p>
            <p className="text-slate-400 text-xs">Answer will be submitted automatically when time runs out</p>
          </div>
        </div>
      )}

      {/* ── Done state ── */}
      {phase === "done" && (
        <div className="flex items-center gap-2 px-4 py-3 rounded-xl bg-green-500/10 border border-green-500/20">
          <svg className="w-4 h-4 text-green-400 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
          </svg>
          <p className="text-green-300 text-sm">Recording stopped — uploading for analysis…</p>
        </div>
      )}

      {/* ── Action buttons ── */}
      <div className="flex items-center gap-3 flex-wrap">
        {/* Replay question */}
        {(phase === "idle" || phase === "ready") && (
          <button
            onClick={() => speak(question.question)}
            disabled={speaking}
            className="secondary-btn text-xs disabled:opacity-40"
            title="Replay question (or press R)"
          >
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            Replay <kbd className="ml-1 text-[10px] opacity-50 font-mono bg-white/10 px-1 rounded">R</kbd>
          </button>
        )}

        {/* Start answering */}
        {(phase === "ready" || phase === "idle") && (
          <button onClick={startAnswering} className="primary-btn text-sm">
            <span className="w-2.5 h-2.5 rounded-full bg-red-400 inline-block" />
            Start Recording
          </button>
        )}

        {/* Stop early */}
        {phase === "answering" && (
          <button onClick={stopAnswering} className="secondary-btn text-sm">
            <span className="w-2.5 h-2.5 rounded bg-white inline-block" />
            Stop &amp; Submit
          </button>
        )}
      </div>

      {/* Keyboard hint */}
      {(phase === "idle" || phase === "ready") && (
        <p className="text-slate-600 text-xs">
          Press <kbd className="font-mono bg-white/10 px-1.5 py-0.5 rounded text-slate-400">R</kbd> to replay the question
        </p>
      )}
    </div>
  );
}
