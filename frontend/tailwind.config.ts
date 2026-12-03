import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";

const config: Config = {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--nc-bg)",
        surface: "var(--nc-card)",
        ink: "var(--nc-ink)",
        muted: "var(--nc-muted)",
        line: "var(--nc-line)",
        primary: {
          DEFAULT: "var(--nc-primary)",
          foreground: "#FFFFFF",
        },
        secondary: {
          DEFAULT: "var(--nc-secondary)",
          foreground: "#FFFFFF",
        },
        success: "var(--nc-success)",
        warning: "var(--nc-warning)",
        danger: "var(--nc-error)",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      borderRadius: {
        sm: "4px",
        md: "8px",
        lg: "12px",
        xl: "15px",
      },
    },
  },
  plugins: [animate],
};

export default config;
