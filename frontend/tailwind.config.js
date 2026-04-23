/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        ink: {
          950: "#0b0d10",
          900: "#11141a",
          800: "#171b22",
          700: "#222832",
          600: "#2d3644",
          500: "#3d4858",
          400: "#5a6678",
          300: "#8a95a7",
          200: "#b7bfcc",
          100: "#d9dee5",
        },
        accent: {
          500: "#66d08f",  // engine "good" green
          600: "#3eb875",
        },
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(255,255,255,0.05), 0 8px 32px -12px rgba(0,0,0,0.6)",
      },
    },
  },
  plugins: [],
};
