// Tombol SOS: konfirmasi, lalu kirim laporan bantuan dengan posisi jika tersedia.
document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("btn-sos");
  const dialog = document.getElementById("sos-dialog");
  if (!button || !dialog) return;

  button.addEventListener("click", () => {
    if (button.hasAttribute("aria-busy")) return;
    dialog.showModal();
  });
  dialog.querySelector("form").addEventListener("submit", async (event) => {
    if (event.submitter?.value !== "send") return;
    event.preventDefault();
    dialog.close();
    const finish = RT.ui.pending(button, {keepFocus:true});
    try {
      const position = await new Promise(resolve => {
        if (!navigator.geolocation) { resolve(null); return; }
        navigator.geolocation.getCurrentPosition(
          resolve, () => resolve(null), {enableHighAccuracy:true, timeout:10000}
        );
      });
      await RT.api.post("/user/lapor", {
        jenis: "sos", lat: position?.coords.latitude ?? null,
        lon: position?.coords.longitude ?? null, deskripsi: "SOS: butuh bantuan segera",
      });
      RT.fmt.toast("SOS terkirim. Tetap tenang, bantuan sedang diproses.", "sukses");
    } catch (error) {
      RT.fmt.toast("Gagal kirim SOS: " + error.message, "error");
    } finally {
      finish();
    }
  });
});
