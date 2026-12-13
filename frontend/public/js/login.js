RT.ui.initTheme();
document.querySelector("[data-theme-toggle]")?.setAttribute("aria-pressed", String(document.documentElement.classList.contains("dark")));
document.getElementById("form-login").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = document.getElementById("msg");
  const btn = ev.target.querySelector("button[type=submit]");
  const finish = RT.ui.pending(btn);
  RT.ui.feedback(msg, "Memproses…");
  try {
    const user = await RT.auth.login(
      document.getElementById("email").value.trim(),
      document.getElementById("password").value
    );
    RT.ui.feedback(msg, "Berhasil masuk. Mengalihkan…", "success");
    if (user.role === "admin" || user.role === "petugas") location.href = "/app/admin/index.html";
    else location.href = "/app/user/index.html";
  } catch (e) {
    RT.ui.feedback(msg, "Gagal masuk: " + e.message, "error");
    finish();
  }
});
