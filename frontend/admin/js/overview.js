window.RT_PAGE = {
  chart: null,
  map: null,
  layer: null,
  range: "hari",

  async init() {
    const u = RT.store.user;
    if (u?.nama) document.getElementById("ov-name").textContent = u.nama.split(" ")[0];
    this.greeting();
    document.getElementById("ov-refresh").addEventListener("click", async () => {
      const btn = document.getElementById("ov-refresh");
      btn.disabled = true;
      try { await this.reload(true); RT.fmt.toast("Data dimuat ulang", "sukses"); }
      catch (e) { RT.fmt.toast("Gagal memuat ulang: " + e.message, "error"); }
      finally { btn.disabled = false; }
    });
    document.querySelectorAll(".ov-range").forEach((b) => {
      if (b.dataset.g === this.range) b.classList.add("rt-btn-ink");
      b.addEventListener("click", () => {
        document.querySelectorAll(".ov-range").forEach((x) => x.classList.remove("rt-btn-ink"));
        b.classList.add("rt-btn-ink");
        this.range = b.dataset.g;
        this.loadChart();
      });
    });
    await this.reload();
  },

  greeting() {
    const h = new Date().getHours();
    const s = h < 11 ? "Selamat pagi" : h < 15 ? "Selamat siang" : h < 19 ? "Selamat sore" : "Selamat malam";
    document.getElementById("ov-greeting").textContent = s;
  },

  async reload(force = false) {
    await Promise.all([this.loadKpi(force), this.loadFeed(force), this.initMap(force)]);
    await Promise.all([this.loadBencana(force), this.loadSumber(force), this.loadChart()]);
  },

  async loadKpi(force = false) {
    const box = document.getElementById("kpi");
    box.innerHTML = Array.from({ length: 4 }).map(() => `<div class="rt-stat"><div class="skeleton" style="height:60px"></div></div>`).join("");
    try {
      const d = await (force ? RT.api.fresh("/admin/dashboard") : RT.api.get("/admin/dashboard"));
      const k = d.kpi;
      const bencanaAktif = d.bencana_aktif || [];
      const cards = [
        { label: "Total gempa", value: this.fmtNum(k.total_gempa), foot: "Sepanjang arsip", ico: "globe", accent: "primary" },
        { label: "Gempa 24 jam", value: this.fmtNum(k.gempa_24_jam), foot: "Realtime aktif", ico: "chart", accent: "accent" },
        { label: "Bencana aktif", value: this.fmtNum(bencanaAktif.length), foot: bencanaAktif.length ? "Perlu perhatian" : "Kondisi tenang", ico: "alert", accent: bencanaAktif.length ? "danger" : "success" },
        { label: "Laporan warga baru", value: this.fmtNum(k.laporan_baru), foot: "Menunggu verifikasi", ico: "file", accent: "info" },
      ];
      const accents = {
        primary: "background:var(--rt-primary-soft);color:var(--rt-primary-strong)",
        accent: "background:var(--rt-accent-soft);color:var(--rt-primary-deep)",
        danger: "background:var(--rt-danger-soft);color:var(--rt-danger)",
        success: "background:var(--rt-success-soft);color:var(--rt-success)",
        info: "background:var(--rt-info-soft);color:var(--rt-info)",
      };
      box.innerHTML = cards.map((c) => `
        <div class="rt-stat rt-fade-in">
          <div class="rt-stat-icon" style="${accents[c.accent]}">${RT.icon.get(c.ico, 20)}</div>
          <div class="rt-stat-label">${c.label}</div>
          <div class="rt-stat-value rt-num">${c.value}</div>
          <div class="rt-stat-foot">${c.foot}</div>
        </div>`).join("");
    } catch (e) { box.innerHTML = `<div class="rt-empty">Gagal: ${e.message}</div>`; }
  },

  async loadBencana(force = false) {
    const box = document.getElementById("bencana-aktif");
    try {
      const d = await (force ? RT.api.fresh("/admin/dashboard") : RT.api.get("/admin/dashboard"));
      const list = d.bencana_aktif || [];
      if (!list.length) {
        box.innerHTML = `<div class="rt-empty"><div class="rt-empty-icon">${RT.icon.get("shieldCheck", 28)}</div>Tidak ada bencana aktif. Sistem dalam keadaan siaga.</div>`;
        return;
      }
      box.innerHTML = list.map((b) => {
        const lvl = b.level;
        const color = lvl === "darurat" ? "var(--rt-danger)" : lvl === "besar" ? "#033e3c" : lvl === "waspada" ? "var(--rt-warning)" : "var(--rt-success)";
        return `<div class="rt-card rt-card-flat rt-card-pad-sm rt-row" style="justify-content:space-between;border-left:4px solid ${color};margin-bottom:10px">
          <div class="rt-col" style="gap:3px">
            <div class="rt-row" style="gap:8px">
              <strong style="font-size:15px">${b.judul}</strong>
              ${b.potensi_tsunami ? '<span class="rt-badge rt-badge-soft-danger">${RT.icon.get("wave")} Tsunami</span>' : ""}
            </div>
            <span class="rt-muted" style="font-size:13px">${b.wilayah || "-"} · M${b.magnitudo ?? "-"} · ${RT.fmt.waktu(b.mulai_pada)}</span>
          </div>
          <span class="rt-badge level" style="background:${color}">${RT.fmt.levelLabel[lvl]}</span>
        </div>`;
      }).join("");
    } catch (e) { box.innerHTML = `<div class="rt-empty">Gagal: ${e.message}</div>`; }
  },

  async loadSumber(force = false) {
    const box = document.getElementById("sumber");
    try {
      const list = await (force ? RT.api.fresh("/sumber/status", { auth: false }) : RT.api.get("/sumber/status", { auth: false }));
      const dot = (s) => s === "online" ? "rt-dot-online" : s === "offline" ? "rt-dot-offline" : "rt-dot-warn";
      box.innerHTML = list.map((s) => `
        <div class="rt-row" style="justify-content:space-between;padding:11px 4px;border-bottom:1px solid var(--rt-border)">
          <span class="rt-row" style="gap:10px">
            <span class="rt-dot ${dot(s.status)}"></span>
            <strong style="font-size:14px">${s.nama}</strong>
          </span>
          <span class="rt-row" style="gap:12px">
            <span class="rt-faint rt-num" style="font-size:12px">${s.terakhir_sukses ? RT.fmt.relatif(s.terakhir_sukses) : "belum ada data"}</span>
            <span class="rt-badge ${s.status === "online" ? "rt-badge-soft-success" : s.status === "offline" ? "rt-badge-soft-danger" : "rt-badge-soft-warning"}">${s.status}</span>
          </span>
        </div>`).join("");
    } catch (e) { box.innerHTML = `<div class="rt-empty">Gagal: ${e.message}</div>`; }
  },

  async loadChart() {
    const canvas = document.getElementById("ov-chart");
    if (!canvas || typeof Chart === "undefined") {
      if (canvas) canvas.parentElement.innerHTML = '<div class="rt-empty">Chart tidak tersedia (offline).</div>';
      return;
    }
    try {
      const data = await RT.api.get(`/gempa/stats?group=${this.range}`, { auth: false });
      let items = data.items || [];
      const slice = this.range === "hari" ? items.slice(-14) : items.slice(-12);
      const labels = slice.map((i) => i.periode);
      const values = slice.map((i) => i.jumlah);
      const css = getComputedStyle(document.documentElement);
      const primary = css.getPropertyValue("--rt-primary").trim() || "#033e3c";
      const muted = css.getPropertyValue("--rt-muted").trim() || "#6b6560";
      const border = css.getPropertyValue("--rt-border").trim() || "#e6e1d6";

      if (this.chart) this.chart.destroy();
      const ctx = canvas.getContext("2d");
      const grad = ctx.createLinearGradient(0, 0, 0, 220);
      grad.addColorStop(0, "rgba(204,120,92,0.28)");
      grad.addColorStop(1, "rgba(204,120,92,0.02)");
      this.chart = new Chart(ctx, {
        type: "line",
        data: {
          labels,
          datasets: [{
            label: "Jumlah gempa", data: values,
            borderColor: primary, backgroundColor: grad, fill: true, tension: .35,
            borderWidth: 2.5, pointRadius: 0, pointHoverRadius: 4, pointHoverBackgroundColor: primary,
          }],
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          plugins: { legend: { display: false }, tooltip: { intersect: false, mode: "index" } },
          scales: {
            x: { grid: { display: false }, ticks: { color: muted, font: { size: 11 }, maxRotation: 0, autoSkipPadding: 12 } },
            y: { beginAtZero: true, grid: { color: border }, ticks: { color: muted, font: { size: 11 }, precision: 0 } },
          },
          interaction: { mode: "index", intersect: false },
        },
      });
    } catch (e) { /* diamkan */ }
  },

  async loadFeed(force = false) {
    const box = document.getElementById("ov-feed");
    box.innerHTML = `<div class="skeleton" style="height:140px"></div>`;
    try {
      const items = await (force ? RT.api.fresh("/gempa/terbaru?limit=8", { auth: false }) : RT.api.get("/gempa/terbaru?limit=8", { auth: false }));
      if (!items.length) { box.innerHTML = `<div class="rt-empty">Belum ada gempa tercatat.</div>`; return; }
      box.innerHTML = `<div class="rt-table-wrap"><table class="rt-table"><thead><tr>
        <th>Waktu</th><th>Magnitudo</th><th>Lokasi</th><th>Kedalaman</th><th>Sumber</th><th>Tsunami</th>
      </tr></thead><tbody>${items.map((g) => {
        const lvl = RT.map.levelForMag(g.magnitudo);
        const color = lvl === "darurat" ? "var(--rt-danger)" : lvl === "besar" ? "#033e3c" : lvl === "waspada" ? "var(--rt-warning)" : "var(--rt-success)";
        return `<tr>
          <td class="rt-num" style="white-space:nowrap;color:var(--rt-muted)">${RT.fmt.waktu(g.waktu_utc)}</td>
          <td><span class="rt-badge" style="background:${color};color:#fff">${RT.fmt.mag(g.magnitudo)}</span></td>
          <td style="max-width:260px" class="rt-truncate">${g.lokasi || g.wilayah || "-"}</td>
          <td class="rt-num">${g.kedalaman_km ?? "-"} km</td>
          <td><span class="rt-faint">${g.sumber}</span></td>
          <td>${g.potensi_tsunami ? '<span class="rt-badge rt-badge-soft-danger">${RT.icon.get("alert")}</span>' : '<span class="rt-faint">—</span>'}</td>
        </tr>`; }).join("")}</tbody></table></div>`;
    } catch (e) { box.innerHTML = `<div class="rt-empty">Gagal: ${e.message}</div>`; }
  },

  async initMap(force = false) {
    if (this.map) return;
    this.map = RT.map.create("ov-map", { zoom: 5 });
    RT.map.loadBoundary(this.map);
    this.layer = L.layerGroup().addTo(this.map);
    try {
      const items = await (force ? RT.api.fresh("/gempa/terbaru?limit=60", { auth: false }) : RT.api.get("/gempa/terbaru?limit=60", { auth: false }));
      items.forEach((g) => RT.map.gempaCircle(this.layer, g));
    } catch (e) {}
  },

  fmtNum(n) {
    if (n == null) return "—";
    return Number(n).toLocaleString("id-ID");
  },
};
