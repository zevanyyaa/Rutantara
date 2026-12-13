RT.ui.initTheme();
document.querySelector("[data-theme-toggle]")?.setAttribute("aria-pressed", String(document.documentElement.classList.contains("dark")));
document.getElementById("form-reg").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = document.getElementById("msg");
  const btn = ev.target.querySelector("button[type=submit]");
  const finish = RT.ui.pending(btn);
  RT.ui.feedback(msg, "Memproses…");
  try {
    const res = await RT.auth.register(
      document.getElementById("email").value.trim(),
      document.getElementById("password").value,
      document.getElementById("nama").value.trim(),
      document.getElementById("telepon").value || null
    );
    RT.ui.feedback(msg, res.pesan, "success");
    setTimeout(() => (location.href = "/app/public/login.html"), 1500);
  } catch (e) {
    RT.ui.feedback(msg, "Gagal daftar: " + e.message, "error");
    finish();
  }
});
