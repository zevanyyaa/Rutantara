window.RT_PAGE = {
  async init() {
    document.getElementById("btn-estimasi").addEventListener("click", () => this.estimasi());
    document.getElementById("form-alert").addEventListener("submit", (e) => { e.preventDefault(); this.kirim(); });
    this.load();
  },
  async estimasi() {
    try {
      const d = await RT.api.get("/admin/alert/estimasi-penerima");
      document.getElementById("estimasi").textContent = `Estimasi penerima: ${d.total} (${d.pesisir} pesisir)`;
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async kirim() {
    const jadwal = document.getElementById("jadwal").value;
    const body = {
      level: document.getElementById("level").value,
      judul: document.getElementById("judul").value,
      isi: document.getElementById("isi").value,
      kanal: document.getElementById("kanal").value,
      terjadwal_pada: jadwal ? new Date(jadwal).toISOString() : null,
    };
    try {
      const a = await RT.api.post("/admin/alert", body);
      RT.fmt.toast(`Alert ${a.status} (${a.jumlah_penerima} penerima)`, "sukses");
      document.getElementById("form-alert").reset();
      this.load();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
  async load() {
    try {
      const rows = await RT.api.get("/admin/alert");
      document.getElementById("alert-list").innerHTML = rows.length ? rows.map((a) => `
        <div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:8px 0">
          <div>
            <strong>${a.judul}</strong>
            <div class="rt-muted" style="font-size:12px">${RT.fmt.levelLabel[a.level]} • ${a.status} • ${a.jumlah_penerima} penerima</div>
          </div>
          <button class="rt-btn" data-tarik="${a.id}" ${a.status==="terkirim"||a.status==="terjadwal"?"":"disabled"}>Tarik</button>
        </div>`).join("") : RT.fmt.empty("Belum ada alert.");
      document.querySelectorAll("[data-tarik]").forEach((b) => b.addEventListener("click", () => this.tarik(b.dataset.tarik)));
    } catch (e) {}
  },
  async tarik(id) {
    try { await RT.api.post(`/admin/alert/${id}/tarik`); RT.fmt.toast("Alert ditarik", "sukses"); this.load(); }
    catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
