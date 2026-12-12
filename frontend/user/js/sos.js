// Tombol SOS: kirim posisi + laporan bantuan.
document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("btn-sos");
  if (!btn) return;
  btn.addEventListener("click", async () => {
    if (!confirm("Kirim sinyal SOS ke petugas dengan posisi Anda?")) return;
    const kirim = async (lat, lon) => {
      try {
        await RT.api.post("/user/lapor", {
          jenis: "sos", lat, lon, deskripsi: "SOS: butuh bantuan segera",
        });
        RT.fmt.toast("SOS terkirim. Tetap tenang, bantuan sedang diproses.", "sukses");
      } catch (e) { RT.fmt.toast("Gagal kirim SOS: " + e.message, "error"); }
    };
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (p) => kirim(p.coords.latitude, p.coords.longitude),
        () => kirim(null, null),
        { enableHighAccuracy: true, timeout: 10000 }
      );
    } else {
      kirim(null, null);
    }
  });
});
