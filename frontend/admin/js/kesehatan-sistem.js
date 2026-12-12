window.RT_PAGE = {
  async init() {
    try {
      const h = await RT.api.get("/health", { auth: false });
      document.getElementById("health").innerHTML = `
        <div class="rt-row" style="justify-content:space-between"><span>Status</span><span class="rt-badge">${h.status}</span></div>
        <div class="rt-row" style="justify-content:space-between"><span>Versi</span><span>${h.versi}</span></div>
        <div class="rt-row" style="justify-content:space-between"><span>Database</span><span class="rt-badge">${h.db}</span></div>
        <div class="rt-row" style="justify-content:space-between"><span>Redis</span><span class="rt-badge">${h.redis}</span></div>
        <h2 class="rt-h2">Sumber</h2>
        ${(h.sumber || []).map((s) => `<div class="rt-row" style="justify-content:space-between"><span>${s.nama}</span><span class="rt-badge">${s.status}</span></div>`).join("")}`;
    } catch (e) { document.getElementById("health").innerHTML = RT.fmt.empty("Gagal: " + e.message); }
  },
};
