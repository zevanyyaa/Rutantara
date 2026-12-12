window.RT_PAGE = {
  init() {
    document.getElementById("btn-zona").addEventListener("click", () => this.simpan());
    this.load();
  },
  async load() {
    try {
      const rows = await RT.api.get("/admin/zona");
      document.getElementById("zona-list").innerHTML = rows.map((z) => `
        <div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:6px 0">
          <span><strong>${z.nama}</strong> (${z.jenis}) ${z.tingkat || ""}</span>
          <button class="rt-btn rt-btn-danger" data-del="${z.id}">Hapus</button>
        </div>`).join("") || RT.fmt.empty("Belum ada zona.");
      document.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => this.hapus(b.dataset.del)));
    } catch (e) {}
  },
  async simpan() {
    let geometri;
    try { geometri = JSON.parse(document.getElementById("geometri").value); }
    catch (err) { RT.fmt.toast("Geometri GeoJSON tidak valid", "error"); return; }
    try {
      await RT.api.post("/admin/zona", {
        nama: document.getElementById("nama").value,
        jenis: document.getElementById("jenis").value,
        geometri,
      });
      RT.fmt.toast("Zona tersimpan", "sukses");
      this.load();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async hapus(id) {
    if (!confirm("Hapus zona?")) return;
    try { await RT.api.del(`/admin/zona/${id}`); this.load(); }
    catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
