/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,jsx}"
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui"],
      },
      colors: {
        surface: {
          DEFAULT: "#0f172a",
          card:    "#1e293b",
          hover:   "#263348",
          border:  "rgba(255,255,255,0.08)",
        },
        accent: {
          DEFAULT: "#3b82f6",
          hover:   "#2563eb",
        },
      },
      keyframes: {
        "fade-up": {
          "0%":   { opacity: "0", transform: "translateY(16px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "count-up": {
          "0%":   { opacity: "0", transform: "scale(0.8)" },
          "100%": { opacity: "1", transform: "scale(1)" },
        },
        "ring-fill": {
          "0%":   { strokeDashoffset: "251" },
          "100%": { strokeDashoffset: "var(--dash)" },
        },
      },
      animation: {
        "fade-up":  "fade-up 0.4s ease both",
        "count-up": "count-up 0.5s ease both",
      },
    },
  },
  plugins: [],
}