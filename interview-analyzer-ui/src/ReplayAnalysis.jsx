import { useState, useEffect, useRef, useCallback } from "react";
import axios from "axios";
import {
  Chart as ChartJS,
  CategoryScale, LinearScale,
  PointElement, LineElement,
  Tooltip, Legend, Filler
} from "chart.js";
import { Line } from "react-chartjs-2";

ChartJS.register(
  CategoryScale, LinearScale,
  PointElement, LineElement,
  Tooltip, Legend, Filler
);

const API = "http://127.0.0.1:8000";

// ── helpers ────────────────────────────────────────────────────────────────
const emotionToNum = (e) => {
  const s = typeof e === "string" ? e : (e?.emotion ?? "neutral");
  return s === "happy" ? 3 : s === "neutral" ? 2 : 1;
};

const numToLabel = (v) => (["", "Other", "Neutral", "Happy"][v] ?? v);

const scoreColor = (v) =>
  v >= 70 ? "#22c55e" : v >= 40 ? "#eab308" : "#ef4444";

// ── ScoreBar ───────────────────────────────────────────────────────────────
function ScoreBar({ label, value }) {
  const pct = Math.min(Math.max(Number(value) || 0, 0), 100);
  return (
    <div>
      <div className="flex justify-between mb-1">
        <span className="text-xs text-slate-400">{label}</span>
        <span className="text-xs font-semibold text-slate-200">{pct.toFixed(1)}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-slate-700 overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-700"
          style={{ width: `${pct}%`, backgroundColor: scoreColor(pct) }}
        />
      </div>
    </div>
  );
}

// ── ReplayAnalysis ─────────────────────────────────────────────────────────
export default function ReplayAnalysis({ recordId, onBack }) {
  const [data, setData]           = useState(null);
  const [loading, setLoading]     = useState(true);
  const [error, setError]         = useState(null);
  const [currentFrame, setCurrentFrame] = useState(0);

  const videoRef    = useRef(null);
  const chartRef    = useRef(null);

  // ── fetch record ──────────────────────────────────────────────────────
  useEffect(() => {
    setLoading(true);
    setError(null);
    axios.get(`${API}/history/${recordId}`)
      .then(r => setData(r.data))
      .catch(e => setError(e.response?.data?.detail ?? "Failed to load session."))
      .finally(() => setLoading(false));
  }, [recordId]);

  // ── video time → frame index ──────────────────────────────────────────
  const handleTimeUpdate = useCallback(() => {
    if (!videoRef.current || !data?.emotion_timeline?.length) return;
    const duration = videoRef.current.duration || 1;
    const t        = videoRef.current.currentTime;
    const total    = data.emotion_timeline.length;
    const idx      = Math.min(Math.floor((t / duration) * total), total - 1);
    setCurrentFrame(idx);

    // move the chart annotation line
    const chart = chartRef.current;
    if (chart) {
      chart.data.datasets[1].data = chart.data.labels.map((_, i) =>
        i === idx ? emotionToNum(data.emotion_timeline[i]) : null
      );
      chart.update("none");   // no animation for real-time feel
    }
  }, [data]);

  // ── chart data ────────────────────────────────────────────────────────
  const timeline = data?.emotion_timeline ?? [];
  const chartData = {
    labels: timeline.map((_, i) => `F${i + 1}`),
    datasets: [
      {
        label: "Emotion",
        data: timeline.map(emotionToNum),
        borderColor: "#38bdf8",
        backgroundColor: "rgba(56,189,248,0.08)",
        fill: true,
        tension: 0.35,
        pointRadius: 2,
        pointHoverRadius: 5,
      },
      {
        // playhead marker — single highlighted point
        label: "Now",
        data: timeline.map((e, i) => (i === currentFrame ? emotionToNum(e) : null)),
        borderColor: "#f97316",
        backgroundColor: "#f97316",
        pointRadius: 7,
        pointHoverRadius: 9,
        showLine: false,
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    animation: { duration: 0 },
    scales: {
      y: {
        min: 0, max: 4,
        ticks: {
          callback: numToLabel,
          color: "#94a3b8",
          stepSize: 1,
        },
        grid: { color: "rgba(255,255,255,0.04)" },
      },
      x: {
        ticks: {
          color: "#94a3b8",
          maxTicksLimit: 20,
          maxRotation: 0,
        },
        grid: { color: "rgba(255,255,255,0.04)" },
      },
    },
    plugins: {
      legend: {
        labels: {
          color: "#cbd5e1",
          boxWidth: 12,
          filter: (item) => item.text !== "Now",
        },
      },
      tooltip: {
        callbacks: {
          label: (ctx) => ` ${numToLabel(ctx.parsed.y)}`,
        },
      },
    },
  };

  // ── current emotion label ─────────────────────────────────────────────
  const currentEmotion = timeline[currentFrame];
  const currentLabel   = typeof currentEmotion === "string"
    ? currentEmotion
    : (currentEmotion?.emotion ?? "—");

  const emotionBadgeColor =
    currentLabel === "happy"   ? "bg-green-500/20 text-green-400 border-green-500/30" :
    currentLabel === "neutral" ? "bg-blue-500/20 text-blue-400 border-blue-500/30"   :
                                 "bg-red-500/20 text-red-400 border-red-500/30";

  // ── render ────────────────────────────────────────────────────────────
  if (loading) return (
    <div className="flex items-center justify-center h-64 text-slate-400 text-sm">
      Loading session…
    </div>
  );

  if (error) return (
    <div className="flex flex-col items-center justify-center h-64 gap-4">
      <p className="text-red-400 text-sm">{error}</p>
      <button onClick={onBack} className="btn-secondary">Back to History</button>
    </div>
  );

  const videoURL = `${API}/videos/${data.video_path}`;

  return (
    <div>
      {/* ── header ── */}
      <div className="flex items-center gap-4 mb-6">
        <button
          onClick={onBack}
          className="btn-secondary flex items-center gap-2 text-xs"
        >
          ← Back
        </button>
        <div>
          <h1 className="page-title mb-0">Replay Analysis</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Session recorded {data.timestamp?.replace("T", " ") ?? "—"}
          </p>
        </div>
      </div>

      {/* ── main grid ── */}
      <div className="grid grid-cols-3 gap-6">

        {/* ── left column: video + emotion badge ── */}
        <div className="col-span-2 flex flex-col gap-6">

          {/* video player */}
          <div className="card p-0 overflow-hidden">
            <video
              ref={videoRef}
              src={videoURL}
              controls
              onTimeUpdate={handleTimeUpdate}
              className="w-full rounded-xl"
              style={{ maxHeight: "420px", background: "#000" }}
            />
          </div>

          {/* current emotion indicator */}
          {timeline.length > 0 && (
            <div className="card flex items-center gap-4">
              <div className="text-xs text-slate-400 font-medium uppercase tracking-wide">
                Current emotion
              </div>
              <span className={`text-xs font-semibold px-3 py-1 rounded-full border capitalize ${emotionBadgeColor}`}>
                {currentLabel}
              </span>
              <div className="text-xs text-slate-500 ml-auto">
                Frame {currentFrame + 1} / {timeline.length}
              </div>
            </div>
          )}

          {/* emotion timeline chart */}
          <div className="card">
            <h2 className="section-title">Emotion Timeline</h2>
            {timeline.length > 0 ? (
              <Line ref={chartRef} data={chartData} options={chartOptions} />
            ) : (
              <p className="text-slate-500 text-sm">No timeline data for this session.</p>
            )}
            <p className="text-xs text-slate-500 mt-3">
              The orange dot tracks your current position in the video.
            </p>
          </div>
        </div>

        {/* ── right column: score summary ── */}
        <div className="flex flex-col gap-6">

          {/* overall score */}
          <div className="card text-center">
            <p className="text-xs text-slate-400 uppercase tracking-wide mb-2">Overall Score</p>
            <p
              className="text-5xl font-bold tabular-nums"
              style={{ color: scoreColor(data.final_score) }}
            >
              {(data.final_score ?? 0).toFixed(1)}
            </p>
            <p className="text-xs text-slate-500 mt-1">out of 100</p>
          </div>

          {/* score bars */}
          <div className="card flex flex-col gap-4">
            <h2 className="section-title mb-0">Score Breakdown</h2>
            <ScoreBar label="Grammar"     value={data.grammar_score} />
            <ScoreBar label="Emotion"     value={data.emotion_score} />
            <ScoreBar label="Eye Contact" value={data.eye_contact_score} />
            <ScoreBar label="Keywords"    value={data.keyword_score} />
            <ScoreBar label="Speech Rate" value={data.speech_rate} />
          </div>

          {/* quick stats */}
          <div className="card flex flex-col gap-3">
            <h2 className="section-title mb-0">Session Stats</h2>
            <div className="flex justify-between text-sm">
              <span className="text-slate-400">Speech Rate</span>
              <span className="text-slate-200 font-medium">
                {(data.speech_rate_wpm ?? 0).toFixed(0)} wpm
              </span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-slate-400">Filler Words</span>
              <span className="text-slate-200 font-medium">{data.filler_count ?? 0}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-slate-400">Timeline Frames</span>
              <span className="text-slate-200 font-medium">{timeline.length}</span>
            </div>
          </div>

          {/* emotion distribution from timeline */}
          {timeline.length > 0 && (() => {
            const counts = timeline.reduce((acc, e) => {
              const lbl = typeof e === "string" ? e : (e?.emotion ?? "neutral");
              acc[lbl] = (acc[lbl] || 0) + 1;
              return acc;
            }, {});
            return (
              <div className="card flex flex-col gap-3">
                <h2 className="section-title mb-0">Emotion Breakdown</h2>
                {Object.entries(counts).map(([lbl, cnt]) => (
                  <div key={lbl} className="flex justify-between text-sm">
                    <span className="text-slate-400 capitalize">{lbl}</span>
                    <span className="text-slate-200 font-medium">
                      {((cnt / timeline.length) * 100).toFixed(0)}%
                    </span>
                  </div>
                ))}
              </div>
            );
          })()}
        </div>
      </div>
    </div>
  );
}
