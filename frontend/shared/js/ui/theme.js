// Terapkan tema sebelum halaman dirender.
(() => {
  let saved;
  try { saved = localStorage.getItem("rt_theme"); } catch {}
  document.documentElement.classList.toggle(
    "dark", saved === "dark" || (!saved && matchMedia("(prefers-color-scheme: dark)").matches)
  );
})();
