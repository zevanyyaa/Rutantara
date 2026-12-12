window.RT_PAGE = {
  async init() {
    document.getElementById("form-backfill").addEventListener("submit", (e) => { e.preventDefault(); this.backfill(); });
    this.load();
  },
  async load() {
    try {
      const list = await RT.api.get("/sumber/status", { auth: false });
      document.getElementById("sumber-status").innerHTML = list.map((s) => `
        <div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:8px 0">
          <strong>${s.nama}</strong>
          <span class="rt-badge" style="background:${s.status==="online"?"var(--rt-success)":s.status==="offline"?"var(--rt-danger)":"var(--rt-warning)"};color:#fff">${s.status}</span>
          <span class="rt-muted" style="font-size:12px">update: ${s.terakhir_sukses ? RT.fmt.relatif(s.terakhir_sukses) : "-"} • latensi: ${s.latensi_ms ?? "-"} ms</span>
        </div>`).join("");
      const errs = await RT.api.get("/admin/sumber/error");
      document.getElementById("sumber-error").innerHTML = errs.filter((e) => e.pesan_error).map((e) =>
        `<div class="rt-muted" style="font-size:13px"><strong>${e.nama}</strong>: ${e.pesan_error}</div>`).join("") || RT.fmt.empty("Tidak ada error.");
    } catch (e) {}
  },
  async backfill() {
    const sel = [...document.getElementById("sumber").selectedOptions].map((o) => o.value);
    const body = { start: document.getElementById("start").value, end: document.getElementById("end").value || null, sumber: sel };
    try {
      RT.fmt.toast("Backfill dimulai (mungkin butuh waktu)…", "info");
      const res = await RT.api.post("/admin/sumber/backfill", body);
      RT.fmt.toast("Backfill selesai: " + JSON.stringify(res.hasil), "sukses");
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
