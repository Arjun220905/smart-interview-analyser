/**
 * CandidateBadge.jsx
 *
 * Displays a colour-coded rating badge based on the candidate's final score.
 *
 * Props:
 *   finalScore  – number (0-100), the final_score from /analyze response
 */

const TIERS = [
  { min: 90, label: "Expert Communicator", bg: "bg-green-500/15",  border: "border-green-500/40",  text: "text-green-400",  dot: "bg-green-400"  },
  { min: 75, label: "Strong Candidate",    bg: "bg-blue-500/15",   border: "border-blue-500/40",   text: "text-blue-400",   dot: "bg-blue-400"   },
  { min: 60, label: "Developing Speaker",  bg: "bg-orange-500/15", border: "border-orange-500/40", text: "text-orange-400", dot: "bg-orange-400" },
  { min:  0, label: "Needs Practice",      bg: "bg-red-500/15",    border: "border-red-500/40",    text: "text-red-400",    dot: "bg-red-400"    },
];

export default function CandidateBadge({ finalScore }) {
  const score = Number(finalScore) || 0;
  const tier  = TIERS.find((t) => score >= t.min) ?? TIERS[TIERS.length - 1];

  return (
    <div className={`inline-flex items-center gap-2 px-4 py-2 rounded-full border ${tier.bg} ${tier.border}`}>
      <span className={`w-2 h-2 rounded-full ${tier.dot}`} />
      <span className={`text-sm font-semibold ${tier.text}`}>{tier.label}</span>
      <span className="text-xs text-slate-400 ml-1">{score.toFixed(0)}%</span>
    </div>
  );
}
