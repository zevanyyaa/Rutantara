RT.ui.initTheme();
document.querySelector("[data-theme-toggle]")?.setAttribute("aria-pressed", String(document.documentElement.classList.contains("dark")));
const requestForm = document.getElementById("form-reset");
const confirmForm = document.getElementById("form-konfirmasi");
let token;
function showResetForm() {
  const incomingToken = new URLSearchParams(location.hash.slice(1)).get("token")
    || new URLSearchParams(location.search).get("token");
  if (!incomingToken) return;
  token = incomingToken;
  history.replaceState(null, "", location.pathname);
  requestForm.classList.remove("rt-col");
  requestForm.hidden = true;
  confirmForm.hidden = false;
  confirmForm.classList.add("rt-col");
  document.querySelector(".rt-auth-card > p").textContent = "Buat kata sandi baru untuk akun Anda.";
}
showResetForm();
window.addEventListener("hashchange", showResetForm);
confirmForm.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = document.getElementById("msg");
  const finish = RT.ui.pending(ev.currentTarget.querySelector("button[type=submit]"));
  RT.ui.feedback(msg, "Memproses…");
  try {
    const res = await RT.api.post("/auth/reset/konfirmasi", {
      token,
      password_baru: document.getElementById("password-baru").value,
    }, { auth: false });
    confirmForm.classList.remove("rt-col");
    confirmForm.hidden = true;
    RT.ui.feedback(msg, res.pesan, "success");
  } catch (e) { RT.ui.feedback(msg, "Gagal: " + e.message, "error"); }
  finally { finish(); }
});
document.getElementById("form-reset").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = document.getElementById("msg");
  const finish = RT.ui.pending(ev.currentTarget.querySelector("button[type=submit]"));
  RT.ui.feedback(msg, "Memproses…");
  try {
    const res = await RT.api.post("/auth/reset", { email: document.getElementById("email").value.trim() }, { auth: false });
    RT.ui.feedback(msg, res.pesan || "Jika email terdaftar, instruksi telah dikirim.", "success");
  } catch (e) { RT.ui.feedback(msg, "Gagal: " + e.message, "error"); }
  finally { finish(); }
});
