import colors from "tailwindcss/colors";
import plugin from "tailwindcss/plugin";

// The technical screener is written in Tailwind colour classes. Each colour here is a
// CSS variable holding its usual value, so dark is unchanged; the light theme swaps
// each shade for its opposite. 500 and 600 swap with each other so that dim text stays
// readable on white.
const NAMES = ["gray", "blue", "red", "green", "yellow", "emerald", "purple", "violet", "amber", "orange", "teal", "sky", "indigo", "rose", "cyan", "pink", "slate"];
const SHADES = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"];
const OPPOSITE = { 50: "950", 100: "950", 200: "900", 300: "800", 400: "700", 500: "600", 600: "500", 700: "300", 800: "200", 900: "100", 950: "50" };
const channels = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(" ");

const swatches = (name) => Object.fromEntries(SHADES.map((s) => [s, `rgb(var(--tw-${name}-${s}) / <alpha-value>)`]));
const dark = { "--tw-white": "255 255 255" }, light = { "--tw-white": "31 31 28" };
for (const name of NAMES) {
  for (const s of SHADES) {
    dark[`--tw-${name}-${s}`] = channels(colors[name][s]);
    light[`--tw-${name}-${s}`] = channels(colors[name][OPPOSITE[s]]);
  }
}

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        white: "rgb(var(--tw-white) / <alpha-value>)",
        ...Object.fromEntries(NAMES.map((n) => [n, swatches(n)])),
        navy: {
          950: "#030712",
          900: "#0a1020",
          800: "#0f172a",
          700: "#111827",
          600: "#1e293b",
        },
      },
    },
  },
  plugins: [plugin(({ addBase }) => addBase({ ":root": dark, '[data-theme="light"]': light }))],
};
