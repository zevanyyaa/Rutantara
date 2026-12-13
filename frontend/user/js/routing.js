// Rute lokal: titik awal eksplisit, hasil terbaru, dan tidak ada garis lurus palsu.
RT.ui.initTheme();
if (!RT.auth.require()) throw new Error("unauthenticated");
document.getElementById("navbar").innerHTML = RT.ui.navbar([
  { href: "/app/user/index.html", label: "Beranda" },
]);
RT.ui.footer();
RT.ui.tzSelector();

const map = RT.map.create("map", { zoom: 6 });
const originLayer = L.layerGroup().addTo(map);
const routeLayer = L.layerGroup().addTo(map);
const info = document.getElementById("rute-info");
const originStatus = document.getElementById("lokasi-status");
const searchButton = document.getElementById("btn-rute");
const gpsButton = document.getElementById("btn-gps");
const profileButton = document.getElementById("btn-profil");
const pinButton = document.getElementById("btn-pin");
const modeSelect = document.getElementById("mode");
const typeSelect = document.getElementById("jenis");
let from = null;
let requestVersion = 0;
let locatingVersion = 0;
let picking = false;

function validLocation(lat, lon) {
  return Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180;
}
function escapeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function showMessage(message, state = "info") {
  info.replaceChildren();
  RT.ui.feedback(document.getElementById("rute-feedback"), message, state);
}
function invalidate(message = "Pilihan berubah. Cari jalur lagi untuk memperbarui hasil.") {
  requestVersion++;
  routeLayer.clearLayers();
  searchButton.removeAttribute("aria-disabled");
  searchButton.removeAttribute("aria-busy");
  searchButton.disabled = !from;
  searchButton.textContent = "Cari jalur";
  showMessage(message);
}
function setOrigin(lat, lon, source, accuracy = null) {
  if (!validLocation(lat, lon)) return false;
  locatingVersion++;
  from = { lat, lon, source, accuracy };
  setPicking(false);
  originLayer.clearLayers();
  const marker = L.marker([lat, lon], { draggable: true }).addTo(originLayer).bindPopup("Titik awal pencarian");
  marker.on("dragend", () => {
    const p = marker.getLatLng();
    setOrigin(p.lat, p.lng, "Pin manual");
  });
  if (accuracy != null && accuracy > 0) {
    L.circle([lat, lon], { radius: accuracy, color: "#b54708", weight: 1, fillOpacity: 0.08, interactive: false }).addTo(originLayer);
  }
  originStatus.textContent = `${source} · ${lat.toFixed(6)}, ${lon.toFixed(6)}` + (accuracy != null ? ` · akurasi ±${Math.round(accuracy)} m` : "");
  map.setView([lat, lon], 15);
  invalidate("Periksa pin awal, lalu cari rute lokal. Geser pin untuk mengoreksi posisi.");
  return true;
}
function getPosition() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject(new Error("GPS tidak didukung."));
    navigator.geolocation.getCurrentPosition(resolve, reject, { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 });
  });
}
async function locate(autoSearch = false) {
  const id = ++locatingVersion;
  const finish = RT.ui.pending(gpsButton);
  if (!autoSearch) RT.ui.feedback(document.getElementById("rute-feedback"), "Memeriksa lokasi perangkat…");
  try {
    const p = await getPosition();
    if (id !== locatingVersion) return;
    const accuracy = p.coords.accuracy;
    if (!setOrigin(p.coords.latitude, p.coords.longitude, "GPS perangkat", accuracy)) {
      showMessage("Koordinat GPS tidak valid. Pilih titik awal di peta.");
      return;
    }
    if (accuracy > 100) {
      showMessage("Akurasi GPS rendah. Periksa dan geser pin ke posisi sebenarnya sebelum mencari rute.");
      return;
    }
    if (autoSearch) await cariRute();
  } catch (e) {
    if (id === locatingVersion) {
      RT.ui.feedback(document.getElementById("rute-feedback"), "GPS tidak tersedia. Pilih titik awal di peta atau gunakan lokasi profil.", "warning");
      if (!autoSearch) pinButton.focus({preventScroll:true});
    }
  } finally {
    finish();
  }
}

async function cariRute() {
  if (searchButton.hasAttribute("aria-busy")) return;
  if (!from) { showMessage("Tentukan titik awal terlebih dahulu."); return; }
  const id = ++requestVersion;
  const origin = { ...from };
  routeLayer.clearLayers();
  const finish = RT.ui.pending(searchButton, {keepFocus:true});
  searchButton.textContent = "Mencari…";
  showMessage("Memeriksa titik terdaftar dan jaringan jalan lokal…");
  const q = new URLSearchParams({ lat: origin.lat, lon: origin.lon, mode: modeSelect.value });
  if (typeSelect.value) q.set("jenis", typeSelect.value);
  try {
    const data = await RT.api.get(`/user/rute/aman?${q}`, { noCache: true });
    if (id !== requestVersion) return;
    if (!data || !data.utama || data.status && data.status !== "ok") {
      showMessage(data?.pesan || "Tidak ada rute lokal yang dapat ditampilkan. Ikuti rambu/petugas evakuasi.");
      return;
    }
    const options = [data.utama, ...(data.alternatif || [])].filter((r) => r && r.sumber === "osrm" && r.geometri?.type === "LineString" && r.geometri.coordinates?.length >= 2);
    if (!options.length) { showMessage("Jaringan jalan belum tersedia. Garis lurus tidak ditampilkan sebagai rute."); return; }
    renderRute(data, options, 0, origin);
  } catch (e) {
    if (id === requestVersion) showMessage("Jalur gagal dimuat. Periksa koneksi lalu coba lagi.", "error");
  } finally {
    if (id === requestVersion) {
      finish();
      searchButton.textContent = "Cari jalur";
    }
  }
}

function renderRute(data, options, selected, origin) {
  routeLayer.clearLayers();
  RT.ui.feedback(document.getElementById("rute-feedback"), "");
  const utama = options[selected];
  const allLayers = L.featureGroup().addTo(routeLayer);
  // Display only the checked route; alternative selection switches geometry and instructions together.
  RT.map.drawRoute(allLayers, utama.geometri);
  L.marker([utama.tujuan.lat, utama.tujuan.lon]).addTo(allLayers)
    .bindPopup("Tujuan: " + escapeText(utama.tujuan.nama));
  L.circleMarker([origin.lat, origin.lon], { radius: 5, color: "#0c6e5e", fillOpacity: 1 }).addTo(allLayers);
  const area = data.wilayah ? ` · ${escapeText(data.wilayah)}` : " · batas radius (bukan batas kota)";
  const radius = Number.isFinite(data.radius_km) ? `Radius ${data.radius_km} km${area}` : "Rute lokal";
  info.innerHTML = `
    <div class="rt-muted">${radius} · ${data.jumlah_kandidat ?? options.length} kandidat diperiksa</div>
    <div class="rt-card rt-col" style="border-left:5px solid var(--rt-primary)">
      <strong>${escapeText(utama.tujuan.nama)}</strong>
      <span class="rt-muted">${escapeText(utama.tujuan.jenis.replaceAll("_", " "))} · ${escapeText(utama.tujuan.wilayah || "Wilayah tidak tercatat")}</span>
      <div class="rt-row" style="flex-wrap:wrap">
        <span class="rt-pill">${RT.icon.get("clock", 15)} ${RT.fmt.durasi(utama.durasi_detik)}</span>
        <span class="rt-pill">${RT.icon.get("route", 15)} ${RT.fmt.jarak(utama.jarak_m / 1000)}</span>
        <span class="rt-pill">Risiko terpetakan: ${escapeText(utama.risiko)}</span>
      </div>
      <div class="rt-muted" style="font-size:13px">${escapeText(data.pesan || "Rute berdasarkan peta; bukan jaminan keamanan aktual.")}</div>
      <details open><summary>Petunjuk jalur</summary>
      <ol style="padding-left:20px">${(utama.petunjuk || []).map((p) => `<li>${escapeText(p)}</li>`).join("")}</ol></details>
      <button class="rt-btn" id="btn-fokus-rute">Fokus jalur di peta</button>
    </div>
    ${options.length > 1 ? '<strong>Pilih tujuan alternatif</strong>' + options.map((r, i) => `
      <button type="button" class="rt-btn ${i === selected ? "rt-btn-primary" : ""}" data-route-index="${i}" aria-pressed="${i === selected}" style="text-align:left;white-space:normal">
        ${escapeText(r.tujuan.nama)} · ${RT.fmt.jarak(r.jarak_m / 1000)} · ${RT.fmt.durasi(r.durasi_detik)}${i === 0 ? " · Rekomendasi" : ""}
      </button>`).join("") : ""}
  `;
  const focus = () => map.fitBounds(allLayers.getBounds(), { padding: [35, 35], maxZoom: 17 });
  document.getElementById("btn-fokus-rute").addEventListener("click", focus);
  info.querySelectorAll("[data-route-index]").forEach(button => button.addEventListener("click", () => {
    const index = Number(button.dataset.routeIndex);
    renderRute(data, options, index, origin);
    info.querySelector(`[data-route-index="${index}"]`).focus({preventScroll:true});
  }));
  focus();
}

searchButton.addEventListener("click", cariRute);
gpsButton.addEventListener("click", () => locate(false));
profileButton.addEventListener("click", () => {
  const u = RT.store.user;
  if (!u || u.lat == null || u.lon == null || !setOrigin(Number(u.lat), Number(u.lon), "Lokasi profil (tersimpan)")) {
    showMessage("Lokasi profil belum tersedia. Pilih GPS atau pin manual.");
  }
});
function setPicking(active) {
  picking = active;
  pinButton.setAttribute("aria-pressed", String(active));
  pinButton.textContent = active ? "Batalkan pemilihan" : "Pilih titik di peta";
  document.getElementById("route-pin-tools").hidden = !active;
  map.getContainer().dataset.picking = String(active);
}
function chooseOrigin({lat, lng}) {
  if (setOrigin(lat, lng, "Pin manual")) searchButton.focus();
}
pinButton.addEventListener("click", () => {
  locatingVersion++;
  setPicking(!picking);
  RT.ui.feedback(document.getElementById("rute-feedback"), picking ? "Pilih posisi awal pada peta." : "");
  if (picking) map.getContainer().focus();
});
document.getElementById("route-center").addEventListener("click", () => chooseOrigin(map.getCenter()));
document.querySelector(".route-map-card").addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !picking) return;
  setPicking(false);
  RT.ui.feedback(document.getElementById("rute-feedback"), "");
  pinButton.focus();
});
map.on("click", ({latlng}) => { if (picking) chooseOrigin(latlng); });
modeSelect.addEventListener("change", () => invalidate());
typeSelect.addEventListener("change", () => invalidate());
searchButton.disabled = true;
locate(true);

// =====================================================================
// Ruang terbuka aman saat gempa (OpenStreetMap + rute jalan kaki)
// =====================================================================

const otButton = document.getElementById("btn-ruang-terbuka");
const otFeedback = document.getElementById("ruang-terbuka-feedback");
const otLayer = L.layerGroup().addTo(map);
// Warna berbeda per peringkat agar mudah dibedakan di peta.
const OT_COLORS = ["#1a7f37", "#b58900", "#a142f4"];
const OT_WIDTHS = [6, 4, 3];

function otSay(message, state = "info") {
  otFeedback.textContent = message || "";
  otFeedback.className = "rt-feedback" + (state && state !== "info" ? ` rt-${state}` : "");
}

function otReset() {
  otLayer.clearLayers();
  otSay("");
}

function otWaktu(detik) {
  if (!Number.isFinite(detik) || detik <= 0) return "-";
  const menit = Math.round(detik / 60);
  return menit < 1 ? "kurang dari 1 menit" : `${menit} menit`;
}

function otLuas(m2) {
  if (!Number.isFinite(m2) || m2 <= 0) return "-";
  return m2 >= 10000
    ? `${(m2 / 10000).toLocaleString("id-ID", { maximumFractionDigits: 1 })} ha`
    : `${Math.round(m2).toLocaleString("id-ID")} m²`;
}

async function cariRuangTerbuka() {
  if (otButton.hasAttribute("aria-busy")) return;
  if (!from) { otSay("Tentukan titik awal lebih dahulu (GPS, profil, atau pin).", "warning"); return; }
  const id = ++requestVersion;
  const origin = { ...from };
  otLayer.clearLayers();
  const finish = RT.ui.pending(otButton, { keepFocus: true });
  otButton.textContent = "Mencari…";
  otSay("Mengambil data bangunan dan ruang terbuka dari OpenStreetMap…");
  try {
    const data = await RT.api.get(`/user/rute/ruang-terbuka?lat=${origin.lat}&lon=${origin.lon}`, { noCache: true });
    if (id !== requestVersion) return;
    if (!data || (data.status !== "ok" && data.status !== "sebagian") || !data.lokasi?.length) {
      otSay(data?.pesan || "Tidak ada ruang terbuka yang dapat ditampilkan.", "warning");
      return;
    }
    otSay("");
    renderRuangTerbuka(data, origin);
  } catch (e) {
    if (id === requestVersion) otSay("Gagal mengambil data ruang terbuka. Coba lagi.", "error");
  } finally {
    if (id === requestVersion) {
      finish();
      otButton.textContent = "Cari ruang terbuka aman";
    }
  }
}

function renderRuangTerbuka(data, origin) {
  const items = data.lokasi || [];
  const bounds = [];
  otLayer.clearLayers();

  // Posisi pengguna.
  L.circleMarker([origin.lat, origin.lon], { radius: 7, color: "#c0392b", weight: 2, fillColor: "#c0392b", fillOpacity: 0.9 })
    .addTo(otLayer).bindPopup("Posisi Anda");
  bounds.push([origin.lat, origin.lon]);

  // Rute jalan kaki + titik aman, warna berbeda per peringkat.
  const rows = items.map((item, i) => {
    const warna = OT_COLORS[i % OT_COLORS.length];
    const punyaRute = item.geometri?.type === "LineString" && item.geometri.coordinates?.length >= 2;
    if (punyaRute) {
      L.geoJSON(item.geometri, {
        style: { color: warna, weight: OT_WIDTHS[i % OT_WIDTHS.length], opacity: 0.85 },
      }).addTo(otLayer);
      item.geometri.coordinates.forEach(([lon, lat]) => bounds.push([lat, lon]));
    }
    L.circleMarker([item.lat, item.lon], {
      radius: 9, color: warna, weight: 2.5, fillColor: warna, fillOpacity: 0.65,
    }).addTo(otLayer).bindPopup(
      `<strong>${escapeText(item.nama)}</strong><br>` +
      `${escapeText(item.label_jenis)} · ${otLuas(item.luas_m2)}<br>` +
      (item.aman
        ? "Jarak ke bangunan tinggi memenuhi ambang aman."
        : "Di bawah ambang jarak aman; jauhi tepi area.") +
      (item.jarak_rute_m != null ? `<br>Rute: ${Math.round(item.jarak_rute_m)} m · ±${otWaktu(item.durasi_detik)}` : "<br>Rute jalan tidak tersedia")
    );
    bounds.push([item.lat, item.lon]);

    const jarakBld = item.jarak_bangunan_m != null
      ? `${Math.round(item.jarak_bangunan_m)} m dari gedung bertingkat${item.tinggi_bangunan_m != null ? ` setinggi ±${Math.round(item.tinggi_bangunan_m)} m` : " terdekat"}`
      : "Tidak ada bangunan tinggi terpetakan";
    const ambang = item.jarak_aman_m != null ? ` (ambang ${Math.round(item.jarak_aman_m)} m)` : "";
    return `
      <div class="rt-card rt-col" style="border-left:5px solid ${warna}">
        <strong>${i + 1}. ${escapeText(item.nama)}</strong>
        <span class="rt-muted">${escapeText(item.label_jenis)} · ${otLuas(item.luas_m2)}</span>
        <div class="rt-row" style="flex-wrap:wrap">
          <span class="rt-pill">${RT.icon.get("route", 15)} ${item.jarak_rute_m != null ? RT.fmt.jarak(item.jarak_rute_m / 1000) : "tanpa rute"}</span>
          <span class="rt-pill">${RT.icon.get("clock", 15)} ${otWaktu(item.durasi_detik)}</span>
          <span class="rt-pill">${item.aman ? "Jarak aman ✓" : "Di bawah ambang"}</span>
        </div>
        <div class="rt-muted" style="font-size:13px">${jarakBld}${ambang}. Posisi ${RT.fmt.jarak(item.jarak_user_m / 1000)} dari Anda.</div>
        ${item.alasan_penalti?.length ? `<div class="rt-muted" style="font-size:13px">Catatan: ${escapeText(item.alasan_penalti.join("; "))}</div>` : ""}
      </div>`;
  }).join("");

  if (bounds.length > 1) map.fitBounds(L.latLngBounds(bounds), { padding: [35, 35], maxZoom: 17 });
  else map.setView([origin.lat, origin.lon], 16);

  info.innerHTML = `
    <div class="rt-muted">${escapeText(data.pesan || "")}</div>
    ${rows}
    <div class="rt-card rt-col" style="border-left:5px solid var(--rt-warning,#b58900)">
      <strong>Batasan dan disclaimer</strong>
      <span class="rt-muted" style="font-size:13px">${escapeText(data.disclaimer || "Hasil hanya estimasi dari data OpenStreetMap.")}</span>
    </div>
  `;
  info.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

otButton.addEventListener("click", cariRuangTerbuka);
