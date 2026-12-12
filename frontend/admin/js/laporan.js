window.RT_PAGE = {
  init() {
    document.getElementById("btn-refresh").addEventListener("click", () => this.load());
    document.getElementById("f-status").addEventListener("change", () => this.load());
    this.load();
  },
  async load() {
    const box = document.getElementById("laporan-list");
    box.innerHTML = RT.fmt.skeleton(3);
    try {
      const status = document.getElementById("f-status").value;
      const data = await RT.api.get("/admin/laporan" + (status ? "?status=" + status : ""));
      box.innerHTML = data.items.length ? data.items.map((l) => `
        <div class="rt-card rt-row" style="justify-content:space-between">
          <div>
            <strong>${l.jenis} ${l.intensitas ? "(" + l.intensitas + ")" : ""}</strong>
            <div class="rt-muted" style="font-size:13px">${l.wilayah || "-"} • ${RT.fmt.waktu(l.waktu_lapor)} • ${l.deskripsi || ""}</div>
          </div>
          <div class="rt-row">
            <span class="rt-badge">${l.status}</span>
            ${l.status === "baru" ? `<button class="rt-btn" data-v="terima" data-id="${l.id}">Terima</button><button class="rt-btn rt-btn-danger" data-v="tolak" data-id="${l.id}">Tolak</button>` : ""}
          </div>
        </div>`).join("") : RT.fmt.empty("Belum ada laporan.");
      box.querySelectorAll("[data-v]").forEach((b) => b.addEventListener("click", () => this.verif(b.dataset.id, b.dataset.v)));
    } catch (e) { box.innerHTML = RT.fmt.empty("Gagal: " + e.message); }
  },
  async verif(id, aksi) {
    try { await RT.api.patch(`/admin/laporan/${id}?aksi=${aksi}`); RT.fmt.toast("Laporan " + aksi, "sukses"); this.load(); }
    catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
