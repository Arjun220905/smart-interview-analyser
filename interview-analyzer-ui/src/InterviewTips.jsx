/**
 * InterviewTips.jsx
 *
 * Fetches three AI-generated interview tips from GET /interview-tips
 * and displays them as a compact panel.
 *
 * Props: none — the component is self-contained.
 */

import { useState, useEffect } from "react";

const API = "http://127.0.0.1:8000";

export default function InterviewTips() {
  const [tips,    setTips]    = useState([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState("");

  useEffect(() => {
    fetch(`${API}/interview-tips`)
      .then((res) => {
        if (!res.ok) throw new Error(`Server ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (Array.isArray(data.tips) && data.tips.length > 0) {
          setTips(data.tips);
        } else {
          throw new Error("Empty tips list");
        }
      })
      .catch((err) => {
        setError("Could not load tips. Check your backend.");
        console.error("[InterviewTips]", err);
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="dashboard-card mb-8 border border-blue-500/20">
      <h3 className="section-title">Quick Interview Tips</h3>

      {loading && (
        <p className="text-blue-300 text-sm animate-pulse">Loading tips…</p>
      )}

      {!loading && error && (
        <p className="text-red-400 text-sm">{error}</p>
      )}

      {!loading && !error && (
        <ul className="flex flex-col gap-3">
          {tips.map((tip, i) => (
            <li key={i} className="flex items-start gap-3">
              <span className="mt-0.5 flex-shrink-0 w-5 h-5 rounded-full bg-blue-500/20
                               text-blue-400 text-xs font-bold flex items-center justify-center">
                {i + 1}
              </span>
              <span className="text-slate-300 text-sm leading-relaxed">{tip}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
