window.RT_PAGE = {
  async init() {
    document.getElementById("btn-refresh").addEventListener("click", () => this.load());
    document.getElementById("f-status").addEventListener("change", () => this.load());
    this.load();
  },
  async load() {
    const list = document.getElementById("bencana-list");
    list.innerHTML = RT.fmt.skeleton(3);
    try {
      const status = document.getElementById("f-status").value;
      const rows = await RT.api.get("/admin/bencana" + (status ? "?status=" + status : ""));
      list.innerHTML = rows.length ? rows.map((b) => `
        <div class="rt-card rt-col status-card ${RT.fmt.levelClass[b.level]}" style="border-left:6px solid var(--level-color)">
          <div class="rt-row" style="justify-content:space-between">
            <strong>${b.judul}</strong>
            <span class="rt-badge level ${RT.fmt.levelClass[b.level]}" style="--level-color:var(--level-color)">${RT.fmt.levelLabel[b.level]}</span>
          </div>
          <div class="rt-muted" style="font-size:13px">Status: ${b.status} • ${b.wilayah || "-"} • M${b.magnitudo || "-"} • mulai ${RT.fmt.waktu(b.mulai_pada)}</div>
          <div class="rt-row">
            <select class="rt-input" data-level="${b.id}" style="width:auto">
              ${["biasa","waspada","besar","darurat"].map((l) => `<option ${l===b.level?"selected":""}>${l}</option>`).join("")}
            </select>
            <button class="rt-btn rt-btn-primary" data-aksi="level" data-id="${b.id}">Ubah level</button>
            <button class="rt-btn rt-btn-danger" data-aksi="akhiri" data-id="${b.id}" ${b.status!=="aktif"?"disabled":""}>Akhiri</button>
            <button class="rt-btn" data-aksi="history" data-id="${b.id}">Riwayat</button>
          </div>
          <div id="hist-${b.id}" class="rt-muted" style="font-size:12px"></div>
        </div>`).join("") : RT.fmt.empty("Belum ada bencana.");
      list.querySelectorAll('button[data-aksi="level"]').forEach((btn) => btn.addEventListener("click", () => this.ubahLevel(btn.dataset.id)));
      list.querySelectorAll('button[data-aksi="akhiri"]').forEach((btn) => btn.addEventListener("click", () => this.akhiri(btn.dataset.id)));
      list.querySelectorAll('button[data-aksi="history"]').forEach((btn) => btn.addEventListener("click", () => this.history(btn.dataset.id)));
    } catch (e) { list.innerHTML = RT.fmt.empty("Gagal: " + e.message); }
  },
  async ubahLevel(id) {
    const level = document.querySelector(`[data-level="${id}"]`).value;
    try {
      await RT.api.patch(`/admin/bencana/${id}`, { level, alasan: "Override admin" });
      RT.fmt.toast("Level diubah ke " + level, "sukses");
      this.load();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async akhiri(id) {
    if (!confirm("Akhiri bencana ini? Data lokasi live akan dihapus.")) return;
    try {
      await RT.api.patch(`/admin/bencana/${id}`, { akhiri: true, alasan: "Diakhiri manual" });
      RT.fmt.toast("Bencana diakhiri", "sukses");
      this.load();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async history(id) {
    try {
      const rows = await RT.api.get(`/admin/bencana/${id}/history`);
      document.getElementById("hist-" + id).innerHTML = rows.map((h) =>
        `• ${h.level_lama || "-"} → ${h.level_baru} — ${h.alasan || ""} (${RT.fmt.waktu(h.created_at)})`).join("<br>");
    } catch (e) {}
  },
};
