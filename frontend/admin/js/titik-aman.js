window.RT_PAGE = {
  init() {
    document.getElementById("form-titik").addEventListener("submit", (e) => { e.preventDefault(); this.simpan(); });
    document.getElementById("discover-btn").addEventListener("click", () => this.discover());
    document.getElementById("discover-gps").addEventListener("click", () => {
      if (!navigator.geolocation) return RT.fmt.toast("GPS tidak tersedia", "error");
      navigator.geolocation.getCurrentPosition((p) => {
        document.getElementById("discover-lat").value = p.coords.latitude;
        document.getElementById("discover-lon").value = p.coords.longitude;
      }, () => RT.fmt.toast("Izin GPS tidak tersedia", "error"), { timeout: 10000 });
    });
    this.load();
  },
  esc(value) { return String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); },
  async discover() {
    const box = document.getElementById("discover-result");
    const btn = document.getElementById("discover-btn");
    const lat = parseFloat(document.getElementById("discover-lat").value);
    const lon = parseFloat(document.getElementById("discover-lon").value);
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat)>90 || Math.abs(lon)>180) { box.textContent = "Masukkan koordinat lokal yang valid."; return; }
    btn.disabled = true;
    box.textContent = "Mencari kandidat lokal…";
    try {
      const q = new URLSearchParams({ lat, lon, radius_m: document.getElementById("discover-radius").value });
      const result = await RT.api.get(`/admin/titik-aman/discover?${q}`, { noCache: true });
      if (result.status !== "ok") { box.textContent = "Layanan OSM tidak tersedia. Masukkan titik dari BPBD secara manual."; return; }
      const candidates = result.kandidat || [];
      box.innerHTML = candidates.map((p,i) => `<div class="rt-card rt-col"><strong>${this.esc(p.nama)}</strong><span class="rt-muted">${this.esc(p.jenis)} · ${Math.round(p.jarak_m)} m · Belum diverifikasi</span><span>${p.lat}, ${p.lon}</span><button class="rt-btn" data-review-index="${i}">Isi formulir untuk ditinjau</button></div>`).join("") || "Tidak ada titik bertag evakuasi di radius ini. Tambahkan data resmi setempat.";
      box.querySelectorAll("[data-review-index]").forEach(b => b.addEventListener("click", () => {
        const p = candidates[Number(b.dataset.reviewIndex)];
        document.getElementById("form-titik").reset();
        for (const k of ["nama", "jenis", "lat", "lon"]) document.getElementById(k).value = p[k];
        document.getElementById("form-titik").scrollIntoView({ behavior: "smooth" });
      }));
    } catch (e) { box.textContent = "Pencarian gagal: " + e.message; }
    finally { btn.disabled = false; }
  },
  async load() {
    try {
      const rows = await RT.api.get("/admin/titik-aman");
      document.getElementById("titik-list").innerHTML = rows.map((t) => `
        <div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:6px 0">
          <span><strong>${this.esc(t.nama)}</strong> (${this.esc(t.jenis)}) • ${t.lat.toFixed(3)},${t.lon.toFixed(3)} ${t.kapasitas || ""} • sumber: ${this.esc(t.sumber || "tidak tercatat")}</span>
          <button class="rt-btn rt-btn-danger" data-del="${t.id}">Hapus</button>
        </div>`).join("") || RT.fmt.empty("Belum ada titik aman.");
      document.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => this.hapus(b.dataset.del)));
    } catch (e) {}
  },
  async simpan() {
    try {
      if (!document.getElementById("review-confirm").checked) return;
      await RT.api.post("/admin/titik-aman", {
        nama: document.getElementById("nama").value,
        jenis: document.getElementById("jenis").value,
        lat: parseFloat(document.getElementById("lat").value),
        lon: parseFloat(document.getElementById("lon").value),
        elevasi_m: parseFloat(document.getElementById("elevasi").value) || null,
        kapasitas: parseInt(document.getElementById("kapasitas").value) || null,
        alamat: document.getElementById("alamat").value || null,
        wilayah: document.getElementById("wilayah").value || null,
      });
      RT.fmt.toast("Titik aman tersimpan", "sukses");
      document.getElementById("form-titik").reset();
      this.load();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async hapus(id) {
    if (!confirm("Hapus titik aman?")) return;
    try { await RT.api.del(`/admin/titik-aman/${id}`); this.load(); }
    catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
