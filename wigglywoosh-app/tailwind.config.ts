import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ink: "#18231f",
        leaf: "#2f6f4e",
        mint: "#e4f3ea",
        cream: "#f8f5ee",
        coral: "#e36a4f"
      }
    }
  },
  plugins: []
};

export default config;
