// Status aplikasi dan panduan tetap dapat dibaca secara terpisah.
(async () => {
  const title = document.getElementById("judul");
  const status = document.getElementById("darurat-status");
  try {
    const response = await RT.api.get("/user/status");
    const event = response.status_bencana;
    if (event?.bencana_id) {
      if (event.judul) title.textContent = event.judul;
      status.dataset.state = "warning";
      status.textContent = event.pesan || "Kejadian tercatat di Rutantara. Ikuti informasi resmi.";
    } else {
      status.textContent = "Belum ada bencana aktif tercatat di Rutantara. Ikuti informasi resmi.";
    }
  } catch {
    status.dataset.state = "warning";
    status.textContent = "Status wilayah belum dapat diperiksa. Panduan umum tersedia di bawah.";
  }
})();
