window.RT_PAGE = {
  init() {
    document.getElementById("btn-cari").addEventListener("click", () => this.load());
    document.getElementById("role").addEventListener("change", () => this.load());
    this.load();
  },
  async load() {
    const box = document.getElementById("users-list");
    box.innerHTML = RT.fmt.skeleton(4);
    const p = new URLSearchParams();
    if (document.getElementById("q").value) p.set("q", document.getElementById("q").value);
    if (document.getElementById("role").value) p.set("role", document.getElementById("role").value);
    try {
      const data = await RT.api.get("/admin/users?" + p.toString());
      box.innerHTML = data.items.map((u) => `
        <div class="rt-card rt-row" style="justify-content:space-between">
          <div>
            <strong>${u.nama || "-"} (${u.email})</strong>
            <div class="rt-muted" style="font-size:12px">${u.role} • ${u.is_aktif ? "aktif" : "nonaktif"} • ${u.is_pesisir ? "pesisir" : ""}</div>
          </div>
          <div class="rt-row">
            <select class="rt-input" data-role="${u.id}" style="width:auto">
              ${["warga","petugas","admin"].map((r) => `<option ${r===u.role?"selected":""}>${r}</option>`).join("")}
            </select>
            <button class="rt-btn" data-save="${u.id}">Simpan</button>
            <button class="rt-btn" data-toggle="${u.id}" data-aktif="${u.is_aktif}">${u.is_aktif ? "Nonaktifkan" : "Aktifkan"}</button>
          </div>
        </div>`).join("") || RT.fmt.empty("Tidak ada pengguna.");
      box.querySelectorAll("[data-save]").forEach((b) => b.addEventListener("click", () => this.saveRole(b.dataset.save)));
      box.querySelectorAll("[data-toggle]").forEach((b) => b.addEventListener("click", () => this.toggle(b.dataset.toggle, b.dataset.aktif === "true")));
    } catch (e) { box.innerHTML = RT.fmt.empty("Gagal: " + e.message); }
  },
  async saveRole(id) {
    const role = document.querySelector(`[data-role="${id}"]`).value;
    try { await RT.api.patch(`/admin/users/${id}`, { role }); RT.fmt.toast("Role diperbarui", "sukses"); this.load(); }
    catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async toggle(id, aktif) {
    try { await RT.api.patch(`/admin/users/${id}`, { is_aktif: !aktif }); this.load(); }
    catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
