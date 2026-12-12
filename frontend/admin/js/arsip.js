window.RT_PAGE = {
  init() {
    document.getElementById("form-arsip").addEventListener("submit", (e) => { e.preventDefault(); this.cari(); });
    this.cari();
  },
  async cari() {
    const box = document.getElementById("arsip-hasil");
    box.innerHTML = RT.fmt.skeleton(4);
    const p = new URLSearchParams({ size: "100" });
    const start = document.getElementById("start").value;
    const end = document.getElementById("end").value;
    const minMag = document.getElementById("minMag").value;
    const wilayah = document.getElementById("wilayah").value;
    if (start) p.set("start", start + "T00:00:00");
    if (end) p.set("end", end + "T23:59:59");
    if (minMag) p.set("minMag", minMag);
    if (wilayah) p.set("wilayah", wilayah);
    try {
      const data = await RT.api.get("/gempa?" + p.toString(), { auth: false });
      document.getElementById("csv").href = "/api/v1/gempa/export.csv?" + p.toString();
      box.innerHTML = `<div class="rt-muted">${data.paginasi.total} hasil (menampilkan ${data.items.length})</div>` +
        data.items.map((g) => `<div class="rt-row" style="justify-content:space-between;border-bottom:1px solid var(--rt-border);padding:6px 0">
          <span><strong>${RT.fmt.mag(g.magnitudo)}</strong> ${g.lokasi || "-"}</span>
          <span class="rt-muted" style="font-size:12px">${RT.fmt.waktu(g.waktu_utc)} • ${g.sumber} • ${g.wilayah || "-"}</span>
        </div>`).join("");
    } catch (e) { box.innerHTML = RT.fmt.empty("Gagal: " + e.message); }
  },
};
