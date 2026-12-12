window.RT_PAGE = {
  async init() {
    const map = RT.map.create("map", { zoom: 5 });
    RT.map.loadBoundary(map);
    const gempaLayer = L.layerGroup().addTo(map);
    const liveLayer = L.layerGroup().addTo(map);
    try {
      const items = await RT.api.get("/gempa/terbaru?limit=200", { auth: false });
      items.forEach((g) => RT.map.gempaCircle(gempaLayer, g));
    } catch (e) {}
    document.getElementById("toggle-live").addEventListener("change", async (ev) => {
      if (!ev.target.checked) { liveLayer.clearLayers(); return; }
      await this.loadLive(liveLayer);
    });
  },
  async loadLive(layer) {
    const status = document.getElementById("live-status");
    try {
      const data = await RT.api.get("/admin/live");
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
