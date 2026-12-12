window.RT_PAGE = {
  async init() {
    const toggle = document.getElementById("toggle-live");
    const map = this.map = RT.map.create("map", { zoom: 5 });
    RT.map.loadBoundary(map);
    const gempaLayer = L.layerGroup().addTo(map);
    const liveLayer = L.layerGroup().addTo(map);
    try {
      const items = await RT.api.get("/gempa/terbaru?limit=100", { auth: false });
      if (toggle.isConnected) items.forEach((g) => RT.map.gempaCircle(gempaLayer, g));
    } catch (e) {}
    if (!toggle.isConnected) return;
    toggle.addEventListener("change", async (ev) => {
      if (!ev.target.checked) { liveLayer.clearLayers(); return; }
      await this.loadLive(liveLayer);
    });
  },
  destroy() { this.map?.remove(); },
  async loadLive(layer) {
    const status = document.getElementById("live-status");
    try {
      const data = await RT.api.get("/admin/live");
      if (!status.isConnected) return;
      if (!data.aktif) {
        layer.clearLayers();
        status.innerHTML = `<span style="color:var(--rt-warning)">${data.pesan}</span>`;
        document.getElementById("posisi-list").textContent = "";
        return;
      }
      status.innerHTML = `<span style="color:var(--rt-danger)">Bencana aktif — menampilkan ${data.posisi.length} posisi (akses diaudit).</span>`;
      layer.clearLayers();
      data.posisi.forEach((p) => L.circleMarker([p.lat, p.lon], { radius: 5, color: "#175cd3", fillOpacity: 0.7 }).addTo(layer));
      document.getElementById("posisi-list").textContent = "Kepadatan (agregat anonim): " + (data.agregat || []).length + " sel grid";
    } catch (e) {
      status.textContent = "Gagal: " + e.message;
    }
  },
};
