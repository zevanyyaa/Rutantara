window.RT_PAGE = {
  init() {
    document.getElementById("form-sim").addEventListener("submit", (e) => { e.preventDefault(); this.run(); });
  },
  async run() {
    const body = {
      skenario: document.getElementById("skenario").value,
      magnitudo: parseFloat(document.getElementById("magnitudo").value) || null,
      kedalaman_km: parseFloat(document.getElementById("kedalaman").value) || 10,
      potensi_tsunami: document.getElementById("tsunami").checked,
    };
    try {
      const res = await RT.api.post("/admin/simulasi", body);
      document.getElementById("hasil-sim").innerHTML =
        `Level: <strong>${res.level}</strong> • bencana_id: ${res.bencana_id || "-"} • gempa ${res.gempa_id}`;
      RT.fmt.toast("Simulasi dijalankan: level " + res.level, "sukses");
    } catch (e) { RT.fmt.toast(e.message, "error"); }
  },
};
