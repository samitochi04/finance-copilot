/** Design tokens mapped directly from the Finance Copilot design system. */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#FFFFFF",
        soft: "#F7F7F5",
        ink: "#0D0D0D",
        secondary: "#6B6B6B",
        muted: "#8A8A8A",
        accent: "#10A37F",
        "accent-dark": "#0B7A5F",
        warn: "#D97706",
        error: "#DC2626",
        line: "#E5E5E5",
        field: "#DADADA",
      },
      fontFamily: {
        sans: [
          "Inter",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "Roboto",
          "sans-serif",
        ],
      },
      fontSize: {
        hero: ["48px", { lineHeight: "1.1", fontWeight: "600" }],
        page: ["32px", { lineHeight: "1.2", fontWeight: "600" }],
        section: ["20px", { lineHeight: "1.3", fontWeight: "600" }],
      },
      borderRadius: {
        sm: "6px",
        md: "12px",
        lg: "20px",
        pill: "999px",
      },
      boxShadow: {
        s: "0 1px 2px rgba(0,0,0,0.05)",
        m: "0 4px 12px rgba(0,0,0,0.08)",
        l: "0 12px 32px rgba(0,0,0,0.10)",
      },
      maxWidth: {
        workspace: "1200px",
      },
      transitionTimingFunction: {
        out: "cubic-bezier(0.16, 1, 0.3, 1)",
      },
    },
  },
  plugins: [],
};
