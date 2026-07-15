import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Dark CAD "model-space" viewport.
        bg: "#14171A",
        panel: "#1B1F24",
        panel2: "#22272E",
        line: "#2D333B",
        ink: "#E6E9EC",
        muted: "#8B949E",
        faint: "#5B646E",
        brand: "#56C7D0",
        // Semantic change colors (kept distinct from brand).
        added: "#3FB950",
        removed: "#F85149",
        modified: "#E3B341",
      },
      fontFamily: {
        display: ["var(--font-display)", "system-ui", "sans-serif"],
        body: ["var(--font-body)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      letterSpacing: {
        title: "0.18em",
      },
    },
  },
  plugins: [],
};

export default config;
