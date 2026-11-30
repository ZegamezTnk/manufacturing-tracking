import type { Config } from "tailwindcss";

// Tokens taken from the design canvas.
export default {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F6F7F9",
        surface: "#FFFFFF",
        line: "#E3E6EB",
        lane: "#EEF0F4",
        ink: "#14171C",
        body: "#3A424E",
        muted: "#5B6472",
        accent: { DEFAULT: "#1D5FD1", soft: "#EAF0FB", strong: "#16479E" },
        warn: { DEFAULT: "#9A3E05", soft: "#FFEEDD", bar: "#D9700F" },
        hold: { DEFAULT: "#4B3FA8", soft: "#EEEBFA" },
        done: { DEFAULT: "#12703C", soft: "#E6F4EA" },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
