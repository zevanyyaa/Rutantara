/** Tailwind CSS config untuk Rutantara (CLI build, tanpa framework). */
module.exports = {
  content: ["./frontend/**/*.{html,js}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: "#0c6e5e", strong: "#084d42", soft: "#d6f0ea" },
        accent: "#e8642c",
        danger: "#b42318",
        warning: "#b54708",
        success: "#067647",
      },
      borderRadius: { rt: "14px" },
    },
  },
  plugins: [],
};
