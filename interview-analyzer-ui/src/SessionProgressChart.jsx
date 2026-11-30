/**
 * SessionProgressChart.jsx
 *
 * Reads the existing "interviewHistory" key from localStorage (written by
 * App.jsx's saveHistory()) and renders a multi-line progress chart.
 *
 * No new data is saved — this component is purely a reader.
 *
 * Fields used from each stored entry:
 *   timestamp     – ISO string, used as the X-axis label
 *   final_score   – primary line
 *   grammar_score – secondary line
 *   face_visibility – sampled face visibility (third line)
 */

import { useMemo } from "react";
import { Line } from "react-chartjs-2";

// Chart.js elements are already registered globally in App.jsx —
// no ChartJS.register() call needed here.

const CHART_OPTIONS = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: "index", intersect: false },
  plugins: {
    legend: {
      labels: { color: "#d1d5db", boxWidth: 12, padding: 16 },
    },
    tooltip: {
      callbacks: {
        label: (ctx) => ` ${ctx.dataset.label}: ${ctx.parsed.y.toFixed(1)}%`,
      },
    },
  },
  scales: {
    x: {
      ticks: { color: "#9ca3af", maxRotation: 30 },
      grid:  { color: "rgba(255,255,255,0.05)" },
    },
    y: {
      min: 0,
      max: 100,
      ticks: { color: "#9ca3af", callback: (v) => `${v}%` },
      grid:  { color: "rgba(255,255,255,0.05)" },
    },
  },
};

function fmtDate(iso) {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      month: "short", day: "numeric",
    });
  } catch {
    return iso ?? "—";
  }
}

export default function SessionProgressChart() {
  // Read and reverse so oldest session is on the left
  const sessions = useMemo(() => {
    try {
      const raw = localStorage.getItem("interviewHistory");
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? [...parsed].reverse() : [];
    } catch {
      return [];
    }
  }, []);

  if (sessions.length === 0) {
    return (
      <div className="dashboard-card mb-8">
        <h3 className="section-title">Session Progress</h3>
        <p className="text-slate-500 text-sm">No previous sessions yet.</p>
      </div>
    );
  }

  const labels = sessions.map((s) => fmtDate(s.timestamp));

  const chartData = {
    labels,
    datasets: [
      {
        label:           "Final Score",
        data:            sessions.map((s) => s.face_visibility == null ? null : s.final_score),
        borderColor:     "#3b82f6",
        backgroundColor: "rgba(59,130,246,0.08)",
        fill:            true,
        tension:         0.35,
        pointRadius:     4,
        pointHoverRadius: 6,
      },
      {
        label:           "Grammar",
        data:            sessions.map((s) => Number(s.grammar_score) || 0),
        borderColor:     "#22c55e",
        backgroundColor: "transparent",
        tension:         0.35,
        pointRadius:     3,
        pointHoverRadius: 5,
      },
      {
        label:           "Face visibility",
        data:            sessions.map((s) => s.face_visibility ?? null),
        borderColor:     "#a855f7",
        backgroundColor: "transparent",
        tension:         0.35,
        pointRadius:     3,
        pointHoverRadius: 5,
      },
    ],
  };

  return (
    <div className="dashboard-card mb-8">
      <div className="flex items-center justify-between mb-4">
        <h3 className="section-title mb-0">Session Progress</h3>
        <span className="text-xs text-slate-500">{sessions.length} session{sessions.length !== 1 ? "s" : ""}</span>
      </div>
      <div style={{ height: "240px" }}>
        <Line data={chartData} options={CHART_OPTIONS} />
      </div>
    </div>
  );
}
