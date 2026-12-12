window.RT_PAGE = {
  init() {
    document.getElementById("form-key").addEventListener("submit", (e) => { e.preventDefault(); this.buat(); });
    this.load();
  },
  async load() {
    try {
      const rows = await RT.api.get("/admin/apikey");
      document.getElementById("key-list").innerHTML = rows.map((k) =>
        `<div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:6px 0">
          <span><strong>${k.nama}</strong> (${k.prefix}…) ${k.is_aktif ? "aktif" : "nonaktif"}</span>
          <span class="rt-muted">${(k.scope || []).join(", ")}</span>
        </div>`).join("") || RT.fmt.empty("Belum ada API key.");
    } catch (e) {}
  },
  async buat() {
    try {
      const res = await RT.api.post("/admin/apikey", {
        nama: document.getElementById("nama").value,
        pemilik: document.getElementById("pemilik").value || null,
        scope: document.getElementById("scope").value.split(",").map((s) => s.trim()).filter(Boolean),
      });
      document.getElementById("new-key").innerHTML =
        `API key (simpan, hanya tampil sekali): <code>${res.api_key}</code>`;
      this.load();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
