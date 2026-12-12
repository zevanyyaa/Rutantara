// Bagikan lokasi live via WebSocket (hanya saat darurat + konsen).
RT.live = { ws: null, watchId: null };

RT.live.startSharing = async function () {
  // minta konsen eksplisit
  const lanjut = confirm(
    "Bagikan lokasi Anda secara live? Lokasi hanya dibagikan saat bencana BESAR/DARURAT dan " +
    "akan dihapus otomatis. Setujui konsen lokasi?"
  );
  if (!lanjut) return;
  try {
    await RT.api.post("/user/konsen", { jenis: "lokasi", disetujui: true });
    await RT.api.post("/user/konsen", { jenis: "lokasi_bencana", disetujui: true });
  } catch (e) { RT.fmt.toast("Gagal menyimpan konsen: " + e.message, "error"); }

  if (!navigator.geolocation) { RT.fmt.toast("Perangkat tidak mendukung geolokasi", "error"); return; }
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const url = `${proto}://${location.host}/ws/lokasi?token=${encodeURIComponent(RT.store.access)}`;
  RT.live.ws = new WebSocket(url);
  RT.live.ws.onmessage = (ev) => {
    const d = JSON.parse(ev.data);
    if (d.tipe === "status") {
      document.getElementById("loc-status").textContent = d.diizinkan ? "berbagi aktif" : "ditolak: " + d.alasan;
      if (!d.diizinkan) RT.fmt.toast("Lokasi tidak dibagikan: " + d.alasan, "peringatan");
    }
    if (d.tipe === "ditolak") RT.fmt.toast(d.pesan, "peringatan");
  };
  RT.live.ws.onopen = () => {
    RT.live.watchId = navigator.geolocation.watchPosition(
      (pos) => {
        if (window.userMarker == null && window.RT_map) {}
        const { latitude, longitude, accuracy } = pos.coords;
        if (window.userMarker) window.userMarker.setLatLng([latitude, longitude]);
        if (RT.live.ws.readyState === 1) {
          RT.live.ws.send(JSON.stringify({ tipe: "posisi", lat: latitude, lon: longitude, akurasi_m: accuracy }));
          document.getElementById("loc-status").textContent = "berbagi aktif";
        }
      },
      (err) => { document.getElementById("loc-status").textContent = "gagal: " + err.message; },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 }
    );
  };
  RT.live.ws.onclose = () => { document.getElementById("loc-status").textContent = "koneksi lokasi tertutup"; };
};

RT.live.stopSharing = function () {
  if (RT.live.watchId != null) navigator.geolocation.clearWatch(RT.live.watchId);
  if (RT.live.ws) RT.live.ws.close();
  RT.live.ws = null;
  document.getElementById("loc-status").textContent = "berbagi dihentikan";
};

document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("btn-share");
  if (btn) {
    btn.addEventListener("click", () => {
      if (RT.live.ws && RT.live.ws.readyState === 1) RT.live.stopSharing();
      else RT.live.startSharing();
    });
  }
});
