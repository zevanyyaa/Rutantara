window.RT_PAGE = {
  escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, character =>
      ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[character]);
  },
  chart: null,
  map: null,
  layer: null,
  range: "hari",

  async init() {
    this.root = document.getElementById("kpi");
    document.getElementById("ov-refresh").addEventListener("click", async (event) => {
      if (event.currentTarget.hasAttribute("aria-busy")) return;
      const finish = RT.ui.pending(event.currentTarget, {keepFocus:true});
      try { await this.reload(true); }
      finally { finish(); }
    });
    document.querySelectorAll(".ov-range").forEach(button => {
      button.addEventListener("click", () => {
        document.querySelectorAll(".ov-range").forEach(item => {
          item.setAttribute("aria-pressed", String(item === button));
        });
        this.range = button.dataset.g;
        this.loadChart();
      });
    });
    await this.reload();
  },

  destroy() {
    this.root = null;
    this.chart?.destroy();
    this.map?.remove();
  },

  async reload(force = false) {
    const status = document.getElementById("ov-status");
    const tasks = [this.loadSumber(force), this.loadFeed(force), this.initMap(force), this.loadChart()];
    if (force) RT.ui.feedback(status, "Memperbarui ringkasan…");
    try {
      const d = await (force ? RT.api.fresh("/admin/dashboard") : RT.api.get("/admin/dashboard"));
      if (!status.isConnected) return;
      this.renderKpi(d.kpi);
      this.renderBencana(d.bencana_aktif || []);
      document.getElementById("ov-queue-summary").textContent = d.kpi.laporan_baru
        ? `${this.fmtNum(d.kpi.laporan_baru)} laporan menunggu verifikasi`
        : "Tidak ada laporan yang menunggu verifikasi.";
      RT.ui.feedback(status, force ? "Ringkasan diperbarui." : "", "success");
    } catch {
      if (!status.isConnected) return;
      RT.ui.feedback(status, "Ringkasan belum dapat diperbarui. Coba muat ulang.", "error");
      if (!this.root.childElementCount) {
        document.getElementById("ov-queue-summary").textContent = "Jumlah laporan belum tersedia.";
        document.getElementById("bencana-aktif").textContent = "Status bencana belum tersedia.";
      }
    }
    await Promise.all(tasks);
  },

  renderKpi(k) {
    const box = this.root;
    const cards = [
      ["Gempa 24 jam", k.gempa_24_jam, "Dalam katalog Rutantara"],
      ["Total gempa", k.total_gempa, "Sepanjang arsip"],
    ];
    box.innerHTML = cards.map(([label,value,foot]) => `
      <div class="rt-stat">
        <div class="rt-stat-label">${label}</div>
        <div class="rt-stat-value rt-num">${this.fmtNum(value)}</div>
        <div class="rt-stat-foot">${foot}</div>
      </div>`).join("");
  },

  renderBencana(list) {
    const box = document.getElementById("bencana-aktif");
    if (!list.length) {
      box.textContent = "Tidak ada bencana aktif di katalog.";
      return;
    }
    box.innerHTML = list.map((b) => {
      const level = b.level;
      const tone = {darurat:"danger", besar:"danger", waspada:"warning"}[level] || "neutral";
      return `<div class="admin-report ov-event-row">
        <div>
          <strong>${this.escape(b.judul)}</strong>
          <p class="rt-muted">${this.escape(b.wilayah || "Wilayah tidak tercatat")} · ${RT.fmt.mag(b.magnitudo)} · ${RT.fmt.waktu(b.mulai_pada)}</p>
          ${b.potensi_tsunami ? '<span class="rt-badge rt-badge-soft-danger">Indikasi tsunami pada catatan</span>' : ""}
        </div>
        <span class="rt-badge rt-badge-soft-${tone}">${RT.fmt.levelLabel[level]||"Status tidak tersedia"}</span>
      </div>`;
    }).join("");
  },

  async loadSumber(force = false) {
    const box = document.getElementById("sumber");
    try {
      const list = await (force ? RT.api.fresh("/sumber/status", { auth: false }) : RT.api.get("/sumber/status", { auth: false }));
      const sourceLabels = { online: "Aktif", offline: "Tidak tersedia", degraded: "Terbatas", unknown: "Belum ada data" };
      const dot = (s) => s === "online" ? "rt-dot-online" : s === "offline" ? "rt-dot-offline" : "rt-dot-warn";
      if (!box.isConnected) return;
      const rank = {offline:0, degraded:1, unknown:2, online:3};
      if (!list.length) { box.textContent = "Belum ada sumber terdaftar."; return; }
      box.innerHTML = [...list].sort((a,b)=>(rank[a.status]??2)-(rank[b.status]??2)).map((s) => `
        <div class="rt-row ov-source-row">
          <span class="rt-row" style="gap:10px">
            <span class="rt-dot ${dot(s.status)}"></span>
            <strong style="font-size:14px">${this.escape(s.nama)}</strong>
          </span>
          <span class="rt-row" style="gap:6px;flex-wrap:wrap;justify-content:flex-end">
            <span class="rt-faint rt-num" style="font-size:12px">${s.terakhir_sukses ? RT.fmt.relatif(s.terakhir_sukses) : ""}</span>
            <span class="rt-badge ${s.status === "online" ? "rt-badge-soft-success" : s.status === "offline" ? "rt-badge-soft-danger" : s.status === "degraded" ? "rt-badge-soft-warning" : "rt-badge-soft-neutral"}">${sourceLabels[s.status] || "Status tidak diketahui"}</span>
          </span>
        </div>`).join("");
    } catch (e) { box.textContent = "Status sumber gagal dimuat: " + e.message; }
  },

  async loadChart() {
    const canvas = document.getElementById("ov-chart");
    if (!canvas || typeof Chart === "undefined") {
      if (canvas) canvas.parentElement.innerHTML = '<div class="rt-empty">Chart tidak tersedia (offline).</div>';
      return;
    }
    const range = this.range;
    try {
      const data = await RT.api.get(`/gempa/stats?group=${range}`, { auth: false });
      if (!canvas.isConnected || range !== this.range) return;
      const items = data.items || [];
      const slice = this.range === "hari" ? items.slice(-14) : items.slice(-12);
      const labels = slice.map((i) => i.periode);
      const values = slice.map((i) => i.jumlah);
      const css = getComputedStyle(document.documentElement);
      const primary = css.getPropertyValue("--rt-primary").trim() || "#033e3c";
      const muted = css.getPropertyValue("--rt-muted").trim() || "#6b6560";
      const border = css.getPropertyValue("--rt-border").trim() || "#e6e1d6";

      if (this.chart) this.chart.destroy();
      const ctx = canvas.getContext("2d");
      const fill = css.getPropertyValue("--rt-primary-soft").trim();
      this.chart = new Chart(ctx, {
        type: "line",
        data: {
          labels,
          datasets: [{
            label: "Jumlah gempa", data: values,
            borderColor: primary, backgroundColor: fill, fill: true, tension: .35,
            borderWidth: 2.5, pointRadius: 0, pointHoverRadius: 4, pointHoverBackgroundColor: primary,
          }],
        },
        options: {
          responsive: true, maintainAspectRatio: false, animation: false,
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
    if (!box.childElementCount) box.innerHTML = `<div class="skeleton" style="height:140px"></div>`;
    try {
      const items = await (force ? RT.api.fresh("/gempa/terbaru?limit=8", { auth: false }) : RT.api.get("/gempa/terbaru?limit=8", { auth: false }));
      if (!items.length) { box.innerHTML = `<div class="rt-empty">Belum ada gempa tercatat.</div>`; return; }
      box.innerHTML = `<div class="rt-table-wrap" role="region" aria-label="Tabel gempa terbaru" tabindex="0"><table class="rt-table"><thead><tr>
        <th>Waktu</th><th>Magnitudo</th><th>Lokasi</th><th>Kedalaman</th><th>Sumber</th><th>Tsunami</th>
      </tr></thead><tbody>${items.map((g) => {
        const lvl = RT.map.levelForMag(g.magnitudo);
        return `<tr>
          <td class="rt-num" style="white-space:nowrap;color:var(--rt-muted)">${RT.fmt.waktu(g.waktu_utc)}</td>
          <td><span class="rt-badge level level-${lvl}">${RT.fmt.mag(g.magnitudo)}</span></td>
          <td class="ov-event-place">${this.escape(g.lokasi || g.wilayah || "—")}</td>
          <td class="rt-num">${g.kedalaman_km ?? "-"} km</td>
          <td><span class="rt-faint">${this.escape(g.sumber)}</span></td>
          <td>${g.potensi_tsunami ? '<span class="rt-badge rt-badge-soft-danger">${RT.icon.get("alert")}</span>' : '<span class="rt-faint">—</span>'}</td>
        </tr>`; }).join("")}</tbody></table></div>`;
    } catch (e) { box.innerHTML = `<div class="rt-empty">Gagal: ${e.message}</div>`; }
  },

  async initMap(force = false) {
    if (this.map && !force) return;
    if (!this.map) {
      this.map = RT.map.create("ov-map", { zoom: 5 });
      RT.map.loadBoundary(this.map);
      this.layer = L.layerGroup().addTo(this.map);
    }
    try {
      const items = await (force ? RT.api.fresh("/gempa/terbaru?limit=60", { auth: false }) : RT.api.get("/gempa/terbaru?limit=60", { auth: false }));
      if (this.root?.isConnected) {
        this.layer.clearLayers();
        items.forEach(g => RT.map.gempaCircle(this.layer, g));
      }
    } catch (e) {}
  },

  fmtNum(n) {
    if (n == null) return "—";
    return Number(n).toLocaleString("id-ID");
  },
};
