/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        cb: {
          primary: "#176B87",
          "primary-dark": "#115066",
          secondary: "#64CCC5",
          soft: "#DAFFFB",
          bg: "#F5FAFC",
          accent: "#FFB86B",
          ink: "#18323D",
          muted: "#536E7A",
        },
      },
      fontFamily: {
        sans: [
          "Inter",
          "Noto Sans Kannada",
          "Noto Sans Devanagari",
          "Noto Sans Tamil",
          "Noto Sans Telugu",
          "system-ui",
          "sans-serif",
        ],
      },
      boxShadow: {
        soft: "0 10px 30px -12px rgba(23, 107, 135, 0.14)",
        glass: "0 8px 32px 0 rgba(23, 107, 135, 0.10)",
      },
      keyframes: {
        kenburns: {
          "0%": { transform: "scale(1.0) translate(0, 0)" },
          "100%": { transform: "scale(1.08) translate(-1.5%, -1%)" },
        },
        fadeIn: {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        kenburns: "kenburns 12s ease-in-out infinite alternate",
        fadeIn: "fadeIn 0.35s ease-out both",
      },
    },
  },
  plugins: [],
};
