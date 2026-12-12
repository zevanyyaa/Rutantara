// Halaman pesisir & tsunami.
RT.ui.initTheme();
if (!RT.auth.require()) throw new Error("unauthenticated");
document.getElementById("navbar").innerHTML = RT.ui.navbar([
  { href: "/app/user/index.html", label: "Beranda" },
]);
RT.ui.footer();
RT.ui.tzSelector();

const map = RT.map.create("map", { zoom: 6 });
const layer = L.layerGroup().addTo(map);
let countdownTimer = null;

async function loadPesisir() {
  const box = document.getElementById("pesisir-status");
  const ev = document.getElementById("evakuasi");
  layer.clearLayers();
  if (countdownTimer) { clearInterval(countdownTimer); countdownTimer = null; }
  try {
    const p = await RT.api.get("/user/pesisir/status");
    if (!p.is_pesisir) {
      box.innerHTML = `<div class="rt-empty">${p.pesan}</div>`;
      ev.innerHTML = RT.fmt.empty("Fitur pesisir hanya untuk penduduk pesisir.");
      return;
    }
    if (p.potensi_tsunami) {
      document.getElementById("tsunami-card").style.borderLeft = "6px solid var(--rt-danger)";
    }
    const estimasi = p.estimasi_label ? ' <span class="rt-badge" style="background:var(--rt-warning);color:#fff">estimasi sistem</span>' : "";
    box.innerHTML = `
      <div class="rt-row" style="justify-content:space-between">
        <strong style="font-size:20px;color:${p.potensi_tsunami ? "var(--rt-danger)" : "var(--rt-success)"}">
          ${p.potensi_tsunami ? "${RT.icon.get('alert')} POTENSI TSUNAMI" : "Tidak ada peringatan tsunami"}${estimasi}
        </strong>
      </div>
      <div>${p.pesan}</div>
      ${p.judul ? `<div class="rt-muted">${p.judul}</div>` : ""}
      ${p.eta_detik != null ? `<div class="rt-stat-big" id="eta" style="color:var(--rt-danger)">${RT.fmt.durasiSampai(p.eta_detik)}</div><div class="rt-muted">Estimasi waktu tiba (bukan peringatan resmi)</div>` : ""}
      ${p.jarak_pantai_km != null ? `<div class="rt-muted">Jarak ke pantai: ± ${RT.fmt.jarak(p.jarak_pantai_km)}</div>` : ""}
    `;
    if (p.potensi_tsunami && p.eta_detik != null) startCountdown(p.eta_detik);
    if (p.potensi_tsunami) {
      RT.fmt.toast("PERINGATAN TSUNAMI: menuju tempat tinggi!", "error");
    }
    // jalur evakuasi
    const j = p.jalur_evakuasi;
    if (j && j.utama && j.utama.sumber === "osrm" && j.utama.geometri) {
      const road = RT.map.drawRoute(layer, j.utama.geometri);
      map.fitBounds(road.getBounds(), { padding: [30, 30], maxZoom: 16 });
      ev.innerHTML = `<div class="rt-card rt-col">
        <strong>Tujuan: ${String(j.utama.tujuan.nama || "Titik evakuasi").replace(/[&<>]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}</strong>
        <span>${RT.icon.get("clock", 15)} ${RT.fmt.durasi(j.utama.durasi_detik)} • ${RT.icon.get("route", 15)} ${RT.fmt.jarak(j.utama.jarak_m / 1000)}</span>
        <span class="rt-muted">Jalur berdasarkan peta. Ikuti petugas dan rambu evakuasi.</span>
      </div>`;
    } else {
      ev.innerHTML = RT.fmt.empty(p.potensi_tsunami ? "Belum ada jalur lokal yang lolos validasi. Ikuti jalur evakuasi resmi; jangan menunggu aplikasi." : "Jalur evakuasi ditampilkan saat ada ancaman tsunami.");
    }
  } catch (e) {
    box.textContent = "Gagal memuat status pesisir: " + e.message;
    ev.textContent = "Jalur terbaru tidak tersedia. Ikuti arahan petugas.";
  }
}

function startCountdown(sec) {
  if (countdownTimer) clearInterval(countdownTimer);
  let left = sec;
  countdownTimer = setInterval(() => {
    left -= 1;
    const el = document.getElementById("eta");
    if (!el) { clearInterval(countdownTimer); return; }
    if (left <= 0) { el.textContent = "SEKARANG"; clearInterval(countdownTimer); return; }
    el.textContent = RT.fmt.durasiSampai(left);
  }, 1000);
}

loadPesisir();
setInterval(loadPesisir, 30000);
