import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/**/*.{js,ts,jsx,tsx,mdx}"
  ],
  theme: {
    extend: {
      colors: {
        surface: "#070a0f",
        panel: "#0b1016",
        border: "#26303a",
        muted: "#8f9baa"
      }
    }
  },
  plugins: []
};

export default config;
