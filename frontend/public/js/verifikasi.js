// Verifikasi email via token di URL.
RT.ui.initTheme();
(async () => {
  const msg = document.getElementById("msg");
  const token = new URLSearchParams(location.hash.slice(1)).get("token")
    || new URLSearchParams(location.search).get("token");
  if (token) history.replaceState(null, "", location.pathname);
  if (!token) {
    RT.ui.feedback(msg,"Tautan verifikasi tidak lengkap. Gunakan tautan dari email.","error");
    return;
  }
  try {
    const res = await RT.api.post("/auth/verify", { token }, { auth: false });
    RT.ui.feedback(msg,res.pesan || "Email berhasil diverifikasi.","success");
  } catch (e) {
    RT.ui.feedback(msg,"Verifikasi gagal: " + e.message,"error");
  }
})();
