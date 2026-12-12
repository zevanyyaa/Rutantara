window.RT_PAGE = {
  sequence: 0,

  init() {
    this.box = document.getElementById("laporan-list");
    this.feedback = document.getElementById("laporan-feedback");
    this.filter = document.getElementById("f-status");
    const preset = new URLSearchParams(location.hash.split("?")[1]).get("status");
    if ([...this.filter.options].some(option => option.value === preset)) this.filter.value = preset;
    this.filter.addEventListener("change", () => this.load(true));
    document.getElementById("btn-refresh").addEventListener("click", () => this.load(false, true));
    return this.load(true);
  },

  async load(clear = false, force = false) {
    const request = ++this.sequence;
    if (clear) this.box.replaceChildren();
    this.box.setAttribute("aria-busy", "true");
    RT.ui.feedback(this.feedback, "Memuat laporan warga…");
    const params = this.filter.value ? "?" + new URLSearchParams({status:this.filter.value}) : "";
    try {
      const path = "/admin/laporan" + params;
      const data = await (force ? RT.api.fresh(path) : RT.api.get(path));
      if (!this.box.isConnected || request !== this.sequence) return;
      this.box.replaceChildren(...data.items.map(report => this.card(report)));
      RT.ui.feedback(this.feedback, data.items.length
        ? `${data.items.length} laporan ditampilkan` : "Tidak ada laporan dalam status ini.");
    } catch {
      if (!this.box.isConnected || request !== this.sequence) return;
      RT.ui.feedback(this.feedback, "Laporan gagal dimuat. Periksa koneksi lalu coba lagi.", "error");
    } finally {
      if (request === this.sequence) this.box.removeAttribute("aria-busy");
    }
  },

  card(report) {
    const statuses = {
      baru:["Menunggu verifikasi","warning"],
      terverifikasi:["Terverifikasi","success"],
      ditolak:["Ditolak","neutral"],
    };
    const [status,tone] = statuses[report.status] || ["Status tidak diketahui","neutral"];
    const el = RT.fmt.el;
    const text = el("div", {}, [
      el("h2", {class:"rt-h3",text:report.jenis.replaceAll("_"," ")+(report.intensitas ? " · "+report.intensitas : "")}),
      el("p", {class:"rt-muted",text:`${report.wilayah || "Wilayah belum diisi"} · ${RT.fmt.waktu(report.waktu_lapor)}`}),
    ]);
    if (report.deskripsi) text.append(el("p", {text:report.deskripsi}));
    const actions = el("div", {class:"admin-action-row"}, [
      el("span", {class:"rt-badge rt-badge-soft-"+tone,text:status}),
    ]);
    if (report.status === "baru") {
      for (const [action,label,style] of [["terima","Verifikasi","rt-btn-primary"],["tolak","Tolak",""]]) {
        actions.append(el("button", {
          type:"button", class:"rt-btn "+style, text:label, "data-v":action, "data-id":report.id,
          onclick:event => this.verify(report.id, action, event.currentTarget.parentElement),
        }));
      }
    }
    return el("article", {class:"rt-card admin-report"}, [text,actions]);
  },

  async verify(id, action, actions) {
    if (actions.querySelector("[aria-busy=true]")) return;
    const finish = [...actions.querySelectorAll("button")].map(button => RT.ui.pending(button, {keepFocus:true}));
    RT.ui.feedback(this.feedback, "Menyimpan keputusan…");
    try {
      await RT.api.patch(`/admin/laporan/${id}?aksi=${action}`);
      if (!this.box.isConnected) return;
      await this.load(false, true);
      if (this.feedback.dataset.state !== "error") RT.ui.feedback(this.feedback,
        action === "terima" ? "Laporan terverifikasi." : "Laporan ditolak.", "success");
      if (this.filter.isConnected) this.filter.focus({preventScroll:true});
    } catch (error) {
      if (this.box.isConnected) RT.ui.feedback(this.feedback, "Keputusan gagal disimpan. "+error.message, "error");
    } finally { finish.forEach(done => done()); }
  },
};
