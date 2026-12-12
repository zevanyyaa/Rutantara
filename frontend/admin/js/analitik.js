window.RT_PAGE = {
  chart: null,
  init() {
    document.getElementById("btn-load").addEventListener("click", () => this.load());
    this.load();
  },
  async load() {
    const group = document.getElementById("group").value;
    try {
      const data = await RT.api.get(`/gempa/stats?group=${group}`, { auth: false });
      const labels = data.items.map((i) => i.periode);
      const values = data.items.map((i) => i.jumlah);
      if (typeof Chart !== "undefined") {
        const ctx = document.getElementById("chart");
        if (this.chart) this.chart.destroy();
        this.chart = new Chart(ctx, {
          type: "bar",
          data: { labels, datasets: [{ label: "Jumlah gempa", data: values, backgroundColor: "#0c6e5e" }] },
          options: { responsive: true, plugins: { legend: { display: false } } },
        });
      } else {
        document.getElementById("chart").outerHTML = "<div class='rt-muted'>Chart.js tidak tersedia (offline).</div>";
      }
      document.getElementById("stats-table").innerHTML = data.items.slice(-12).map((i) =>
        `<div class="rt-row" style="justify-content:space-between"><span>${i.periode}</span><span>${i.jumlah} gempa • maks M${i.maks_magnitudo} • rata M${i.rata_magnitudo}</span></div>`).join("") || RT.fmt.empty();
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
