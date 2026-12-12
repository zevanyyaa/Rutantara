// Halaman mode darurat: ambil detail bencana aktif terbaru.
(async () => {
  try {
    const s = await RT.api.get("/user/status");
    const sb = s.status_bencana || {};
    if (sb.judul) document.getElementById("judul").textContent = sb.judul;
    if (sb.pesan) {
      const p = document.createElement("p");
      p.className = "rt-muted";
      p.textContent = sb.pesan;
      document.getElementById("darurat").insertBefore(p, document.getElementById("darurat").lastChild);
    }
  } catch (e) { /* gunakan judul default */ }
})();
