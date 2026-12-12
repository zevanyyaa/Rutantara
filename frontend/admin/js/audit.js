window.RT_PAGE = {
  init() {
    document.getElementById("btn-load").addEventListener("click", () => this.load());
    this.load();
  },
  async load() {
    const box = document.getElementById("audit-list");
    box.innerHTML = RT.fmt.skeleton(5);
    const aksi = document.getElementById("aksi").value;
    try {
      const data = await RT.api.get("/admin/audit" + (aksi ? "?aksi=" + encodeURIComponent(aksi) : ""));
      box.innerHTML = data.items.map((a) => `
        <div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:6px 0">
          <span><strong>${a.aksi}</strong> ${a.entitas || ""} ${a.entitas_id || ""}</span>
          <span class="rt-muted" style="font-size:12px">${a.actor_id ? a.actor_id.slice(0,8) : "-"} • ${RT.fmt.waktu(a.created_at)}</span>
        </div>`).join("") || RT.fmt.empty("Belum ada log.");
    } catch (e) { box.innerHTML = RT.fmt.empty("Gagal: " + e.message); }
  },
};
