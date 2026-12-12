window.RT_PAGE = {
  async init() {
    try {
      const rows = await RT.api.get("/admin/settings");
      const box = document.getElementById("settings-list");
      if (!rows.length) { box.innerHTML = RT.fmt.empty("Belum ada pengaturan tersimpan. Jalankan seed atau simpan nilai baru."); }
      box.innerHTML += rows.map((s) => `
        <div class="rt-card rt-col">
          <strong>${s.key}</strong>
          <span class="rt-muted" style="font-size:12px">${s.deskripsi || ""}</span>
          <textarea class="rt-input" data-key="${s.key}" rows="3">${JSON.stringify(s.value, null, 2)}</textarea>
          <button class="rt-btn" data-save="${s.key}">Simpan</button>
        </div>`).join("");
      // tambah form tingkat ambang baru
      box.innerHTML += `
        <div class="rt-card rt-col">
          <strong>level_thresholds</strong>
          <textarea class="rt-input" data-key="level_thresholds" rows="4">{"besar_mag":6.0,"darurat_mag":7.0,"besar_depth_km":70.0,"darurat_shallow_km":50.0,"darurat_near_coast_km":100.0}</textarea>
          <button class="rt-btn" data-save="level_thresholds">Simpan ambang</button>
        </div>`;
      box.querySelectorAll("[data-save]").forEach((b) => b.addEventListener("click", () => this.simpan(b.dataset.save)));
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async simpan(key) {
    const ta = document.querySelector(`[data-key="${key}"]`);
    let value;
    try { value = JSON.parse(ta.value); }
    catch (err) { RT.fmt.toast("JSON tidak valid", "error"); return; }
    try {
      await RT.api.put("/admin/settings", { key, value, deskripsi: null });
      RT.fmt.toast("Pengaturan tersimpan", "sukses");
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
