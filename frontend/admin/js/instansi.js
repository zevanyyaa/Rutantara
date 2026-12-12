window.RT_PAGE = {
  init() {
    document.getElementById("form-inst").addEventListener("submit", (e) => { e.preventDefault(); this.simpan(); });
    this.load();
  },
  async load() {
    try {
      const rows = await RT.api.get("/admin/instansi");
      document.getElementById("inst-list").innerHTML = rows.map((i) =>
        `<div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:6px 0">
          <span><strong>${i.nama}</strong> ${i.jenis || ""} ${i.wilayah || ""}</span>
          <span class="rt-muted">${i.kontak || ""}</span>
        </div>`).join("") || RT.fmt.empty("Belum ada instansi.");
    } catch (e) {}
  },
  async simpan() {
    try {
      await RT.api.post("/admin/instansi", {
        nama: document.getElementById("nama").value,
        jenis: document.getElementById("jenis").value || null,
        wilayah: document.getElementById("wilayah").value || null,
        kontak: document.getElementById("kontak").value || null,
      });
      RT.fmt.toast("Instansi tersimpan", "sukses");
      document.getElementById("form-inst").reset();
      this.load();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
