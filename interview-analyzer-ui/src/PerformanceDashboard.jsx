/**
 * PerformanceDashboard.jsx
 *
 * Displays a horizontal bar chart of five key scores plus a circular
 * Final Score ring — all built on the Chart.js instance that App.jsx
 * already registered, so no duplicate registration is needed.
 *
 * Props:
 *   result  – the raw /analyze JSON response (or null for placeholder mode)
 *
 * Field mapping (backend → display label):
 *   final_score       → Final Score
 *   grammar_score     → Grammar
 *   emotion_score     → Confidence   (emotion proxy)
 *   eye_contact_score → Eye Contact
 *   answer_score      → Answer Relevance
 */

import { Bar, Doughnut } from "react-chartjs-2";

// ── colour helpers ────────────────────────────────────────────────────────
const scoreColor = (v) =>
  v >= 70 ? "#22c55e" : v >= 40 ? "#eab308" : "#ef4444";

// ── placeholder values shown before any analysis runs ────────────────────
const PLACEHOLDER = {
  final_score:       0,
  grammar_score:     0,
  emotion_score:     0,
  eye_contact_score: 0,
  answer_score:      0,
};

export default function PerformanceDashboard({ result }) {
  // Merge real data over placeholders so missing fields default to 0
  const d = { ...PLACEHOLDER, ...result };

  const scores = [
    { label: "Grammar",          value: d.grammar_score },
    { label: "Confidence",       value: d.emotion_score },
    { label: "Eye Contact",      value: d.eye_contact_score },
    { label: "Answer Relevance", value: d.answer_score },
  ];

  // ── Horizontal bar chart ──────────────────────────────────────────────
  const barData = {
    labels: scores.map((s) => s.label),
    datasets: [
      {
        label: "Score",
        data: scores.map((s) => Math.min(Number(s.value) || 0, 100)),
        backgroundColor: scores.map((s) => scoreColor(Number(s.value) || 0)),
        borderRadius: 6,
        borderSkipped: false,
      },
    ],
  };

  const barOptions = {
    indexAxis: "y",          // horizontal bars
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: { label: (ctx) => ` ${ctx.parsed.x.toFixed(1)}%` },
      },
    },
    scales: {
      x: {
        min: 0,
        max: 100,
        ticks: { color: "#9ca3af", callback: (v) => `${v}%` },
        grid:  { color: "rgba(255,255,255,0.05)" },
      },
      y: {
        ticks: { color: "#d1d5db", font: { size: 12 } },
        grid:  { display: false },
      },
    },
  };

  // ── Doughnut / ring for Final Score ──────────────────────────────────
  const finalVal  = Math.min(Number(d.final_score) || 0, 100);
  const ringColor = scoreColor(finalVal);

  const ringData = {
    datasets: [
      {
        data: [finalVal, 100 - finalVal],
        backgroundColor: [ringColor, "rgba(255,255,255,0.06)"],
        borderWidth: 0,
        circumference: 270,
        rotation: -135,
      },
    ],
  };

  const ringOptions = {
    responsive: true,
    cutout: "78%",
    plugins: { legend: { display: false }, tooltip: { enabled: false } },
  };

  const isPlaceholder = !result;

  return (
    <div className="dashboard-card mb-8">
      <h3 className="section-title">Performance Dashboard</h3>

      {isPlaceholder && (
        <p className="text-xs text-slate-500 mb-4">
          Run an analysis to populate this dashboard.
        </p>
      )}

      <div className="flex flex-col lg:flex-row gap-8 items-start">

        {/* ── Final Score ring ─────────────────────────────────────────── */}
        <div className="flex flex-col items-center gap-2 min-w-[160px]">
          <div className="relative w-36 h-36">
            <Doughnut data={ringData} options={ringOptions} />
            {/* centred label */}
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span
                className="text-3xl font-bold tabular-nums"
                style={{ color: ringColor }}
              >
                {finalVal.toFixed(0)}
              </span>
              <span className="text-xs text-slate-400">/ 100</span>
            </div>
          </div>
          <p className="text-sm font-semibold text-slate-200">Final Score</p>
          {/* colour legend */}
          <div className="flex gap-3 text-xs text-slate-400 mt-1">
            <span className="flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-green-500 inline-block" />
              70+
            </span>
            <span className="flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-yellow-400 inline-block" />
              40–69
            </span>
            <span className="flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-red-500 inline-block" />
              &lt;40
            </span>
          </div>
        </div>

        {/* ── Horizontal bar chart ─────────────────────────────────────── */}
        <div className="flex-1 w-full" style={{ minHeight: "180px" }}>
          <Bar data={barData} options={barOptions} />
        </div>

      </div>
    </div>
  );
}
