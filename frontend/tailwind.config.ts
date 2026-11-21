import type { Config } from "tailwindcss";

export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { 50: "#ecfdf8", 100: "#d1faec", 200: "#a7f3da", 300: "#6ee7c3", 400: "#34d3a6", 500: "#10b98a", 600: "#059673", 700: "#04785f", 800: "#065f4d", 900: "#064e40", 950: "#022c25" },
        sun: { 50: "#fff8ed", 100: "#ffefd4", 200: "#ffdba8", 300: "#ffc070", 400: "#ff9a37", 500: "#fe7c11", 600: "#ef6107", 700: "#c64808", 800: "#9d390f", 900: "#7e3110" },
        ink: { 50: "#f6f7f9", 100: "#eceef2", 200: "#d5dae2", 300: "#b0b9c9", 400: "#8593ab", 500: "#667591", 600: "#515e78", 700: "#424c62", 800: "#394153", 900: "#1e2330", 950: "#121620" },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "var(--font-sans)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        soft: "0 1px 2px rgba(16,24,40,.04), 0 4px 16px -4px rgba(16,24,40,.08)",
        lift: "0 2px 4px rgba(16,24,40,.04), 0 16px 40px -12px rgba(4,120,95,.25)",
        glow: "0 0 0 4px rgba(16,185,138,.15)",
      },
      borderRadius: { "4xl": "2rem" },
      keyframes: {
        "fade-up": { "0%": { opacity: "0", transform: "translateY(8px)" }, "100%": { opacity: "1", transform: "none" } },
        "pulse-ring": { "0%": { boxShadow: "0 0 0 0 rgba(239,68,68,.45)" }, "70%": { boxShadow: "0 0 0 10px rgba(239,68,68,0)" }, "100%": { boxShadow: "0 0 0 0 rgba(239,68,68,0)" } },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-10px)" } },
        shimmer: { "100%": { transform: "translateX(100%)" } },
      },
      animation: {
        "fade-up": "fade-up .45s cubic-bezier(.2,.8,.2,1) both",
        "pulse-ring": "pulse-ring 1.8s infinite",
        float: "float 6s ease-in-out infinite",
        shimmer: "shimmer 1.6s infinite",
      },
    },
  },
  plugins: [],
} satisfies Config;
