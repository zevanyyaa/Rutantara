// Verifikasi email via token di URL.
RT.ui.initTheme();
(async () => {
  const msg = document.getElementById("msg");
  const token = new URLSearchParams(location.search).get("token");
  if (!token) {
    msg.style.color = "var(--rt-danger)";
    msg.textContent = "Token verifikasi tidak ditemukan di tautan.";
    return;
  }
  try {
    const res = await RT.api.post("/auth/verify", { token }, { auth: false });
    msg.style.color = "var(--rt-success)";
    msg.textContent = res.pesan || "Email berhasil diverifikasi.";
    RT.fmt.toast("Email terverifikasi.", "sukses");
  } catch (e) {
    msg.style.color = "var(--rt-danger)";
    msg.textContent = "Verifikasi gagal: " + e.message;
  }
})();
