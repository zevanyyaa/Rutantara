// Dashboard warga — versi lengkap: status, peta, aksi, rute, pesisir, keluarga, gempa.
RT.ui.initTheme();
if (!RT.auth.require()) throw new Error("unauthenticated");

document.getElementById("navbar").innerHTML = RT.ui.navbar([
  { href: "/app/user/index.html", label: "Beranda" },
  { href: "/app/user/riwayat.html", label: "Riwayat" },
  { href: "/app/user/keluarga.html", label: "Keluarga" },
  { href: "/app/user/profil.html", label: "Profil" },
  { href: "#", label: "Keluar" },
]);
document.querySelectorAll("#navbar a").forEach((a) => {
  if (a.textContent === "Keluar") a.addEventListener("click", (e) => { e.preventDefault(); RT.auth.logout(); });
});
RT.ui.footer();
RT.ui.tzSelector();

const map = RT.map.create("map", { zoom: 5 });
RT.map.loadBoundary(map);
const gempaLayer = L.layerGroup().addTo(map);
let userMarker = null;
let userPos = null;
const user = RT.store.user || {};

// ---- greeting ----
(function () {
  const h = new Date().getHours();
  const s = h < 11 ? "Selamat pagi" : h < 15 ? "Selamat siang" : h < 19 ? "Selamat sore" : "Selamat malam";
  document.getElementById("dash-greeting").textContent = s + " · Dashboard warga";
  document.getElementById("dash-name").textContent = (user.nama || "Warga").split(" ")[0];
  if (user.wilayah_tugas) document.getElementById("dash-wilayah").textContent = user.wilayah_tugas;
})();

function escapeText(v) { return String(v??"").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function levelForMag(m) { return RT.map.levelForMag(m); }

function setStatus(s) {
  const sb = s.status_bencana || {};
  const level = sb.level || "biasa";
  const card = document.getElementById("status-card");
  card.className = "rt-card status-card " + (RT.fmt.levelClass[level] || "status-aman");
  card.style.borderLeft = "5px solid var(--level-color, var(--rt-success))";
  const badge = document.getElementById("status-level");
  badge.textContent = RT.fmt.levelLabel[level] || "Belum tersedia";
  badge.className = "rt-badge" + (level === "biasa" ? "" : " level");
  if (level !== "biasa") badge.style.setProperty("--level-color", "var(--level-color)");
  document.getElementById("status-title").textContent = sb.pesan || "Belum tersedia";
  document.getElementById("status-sub").textContent = sb.judul || "";
  document.getElementById("status-time").textContent = "Diperbarui " + RT.fmt.waktu(new Date().toISOString());
  const meta = [];
  if (sb.magnitudo != null) meta.push(`<span class="rt-pill">${RT.fmt.mag(sb.magnitudo)}</span>`);
  if (sb.jarak_km != null) meta.push(`<span class="rt-pill">${RT.fmt.jarak(sb.jarak_km)} dari Anda</span>`);
  if (s.rute) meta.push(`<span class="rt-pill">Rute: ${s.rute.tujuan}</span>`);
  document.getElementById("status-meta").innerHTML = meta.join("") || '<span class="rt-faint" style="font-size:12px">Belum ada aktivitas yang tercatat di sistem.</span>';
  if (level === "darurat" && window.RT.uitriggerDarurat) RT.uitriggerDarurat(sb);
}

async function loadStatus() {
  try {
    const s = await RT.api.get("/user/status");
    setStatus(s);
    if (s.rute) {
      document.getElementById("route-info").innerHTML = `
        <div class="rt-col" style="gap:4px">
          <strong style="font-size:14px">${s.rute.tujuan}</strong>
          <span class="rt-row" style="gap:6px;flex-wrap:wrap">
            <span class="rt-pill">${RT.fmt.durasi(s.rute.durasi_detik)}</span>
            <span class="rt-pill">${RT.fmt.jarak(s.rute.jarak_m / 1000)}</span>
          </span>
          <a class="rt-btn rt-btn-sm" href="/app/user/rute.html" style="align-self:flex-start;margin-top:4px">Lihat rute lengkap</a>
        </div>`;
    } else {
      document.getElementById("route-info").textContent = (s.status_bencana?.level === "besar" || s.status_bencana?.level === "darurat") ? "Belum ada jalur lokal yang lolos validasi. Ikuti petugas/rambu evakuasi." : "Belum ada bencana aktif yang tercatat. Cari rute lokal melalui menu Rute Aman.";
    }
  } catch (e) { document.getElementById("status-level").textContent="Tidak tersedia"; document.getElementById("status-title").textContent="Status terbaru belum dapat diperiksa"; document.getElementById("status-sub").textContent="Ikuti informasi resmi BMKG/PVMBG dan petugas."; document.getElementById("status-meta").replaceChildren(); document.getElementById("status-time").textContent="Koneksi/status gagal"; document.getElementById("route-info").textContent = "Status rute terbaru tidak tersedia."; RT.fmt.toast("Gagal memuat status: " + e.message, "error"); }
}

async function loadGempa() {
  try {
    const items = await RT.api.get("/gempa/terbaru?limit=100", { auth: false });
    gempaLayer.clearLayers();
    items.forEach((g) => RT.map.gempaCircle(gempaLayer, g));
    document.getElementById("gempa-count").textContent = items.length + " gempa tercatat";
    const box = document.getElementById("terbaru");
    box.innerHTML = items.length ? `
      <table class="rt-table">
        <thead><tr><th>Waktu</th><th>Magnitudo</th><th>Lokasi</th><th>Wilayah</th><th>Kedalaman</th><th>Sumber</th><th>Catatan</th></tr></thead>
        <tbody>${items.map((g) => {
          const lvl = levelForMag(g.magnitudo);
          const color = lvl === "darurat" ? "var(--rt-danger)" : lvl === "besar" ? "#c2542a" : lvl === "waspada" ? "var(--rt-warning)" : "var(--rt-success)";
          return `<tr>
            <td class="rt-num" style="white-space:nowrap;color:var(--rt-muted)">${RT.fmt.waktu(g.waktu_utc)}</td>
            <td><span class="rt-badge" style="background:${color};color:#fff">${RT.fmt.mag(g.magnitudo)}</span> <span style="font-size:11px;color:var(--rt-muted)">${RT.fmt.levelLabel[lvl]}</span></td>
            <td style="max-width:280px" class="rt-truncate">${g.lokasi || "-"}</td>
            <td>${g.wilayah || "-"}</td>
            <td class="rt-num">${g.kedalaman_km != null ? Number(g.kedalaman_km).toFixed(0) + " km" : "-"}</td>
            <td><span class="rt-faint">${g.sumber}</span></td>
            <td>${g.potensi_tsunami ? '<span class="rt-faint">'+escapeText(g.potensi_tsunami)+'</span>' : '<span class="rt-faint">—</span>'}</td>
          </tr>`;
        }).join("")}</tbody>
      </table>` : RT.fmt.empty("Belum ada gempa tercatat.");
    RT.map.fitToPoints(map, gempaLayer, userPos);
  } catch (e) { document.getElementById("terbaru").innerHTML = RT.fmt.empty("Gagal memuat data: " + e.message); }
}

async function loadPesisir() {
  try {
    const p = await RT.api.get("/user/pesisir/status");
    if (p.is_pesisir) document.getElementById("link-pesisir").style.display = "";
    const badge = document.getElementById("pesisir-badge");
    badge.textContent = p.is_pesisir ? (p.potensi_tsunami ? "POTENSI TSUNAMI" : "Pesisir") : "Bukan pesisir";
    badge.className = "rt-badge " + (p.potensi_tsunami ? "rt-badge-soft-danger" : p.is_pesisir ? "rt-badge-soft-warning" : "rt-badge-soft-success");
    const info = document.getElementById("pesisir-info");
    if (!p.is_pesisir) { info.textContent = p.pesan || "Anda tidak berada di kawasan pesisir."; return; }
    const parts = [`<strong>${p.pesan || ""}</strong>`];
    if (p.eta_detik != null) parts.push(`<span class="rt-pill">ETA ± ${RT.fmt.durasi(p.eta_detik)}</span>`);
    if (p.jarak_pantai_km != null) parts.push(`<span class="rt-pill">Pantai ± ${RT.fmt.jarak(p.jarak_pantai_km)}</span>`);
    if (p.jalur_evakuasi && p.jalur_evakuasi.utama) parts.push(`<span class="rt-pill">Evakuasi: ${p.jalur_evakuasi.utama.tujuan.nama}</span>`);
    if (p.estimasi_label) parts.push(`<span class="rt-muted" style="font-size:12px">Estimasi sistem, bukan peringatan resmi.</span>`);
    info.innerHTML = `<div class="rt-col" style="gap:8px">${parts.join("")}<a class="rt-btn rt-btn-sm" href="/app/user/pesisir.html" style="align-self:flex-start">Buka halaman pesisir</a></div>`;
  } catch (e) { document.getElementById("pesisir-info").textContent = "Gagal memuat: " + e.message; }
}

async function loadKeluarga() {
  try {
    const rows = await RT.api.get("/user/checkin");
    const el = document.getElementById("keluarga-info");
    if (!rows.length) { el.textContent = "Belum ada check-in. Kabari keluarga Anda bahwa Anda aman."; return; }
    const last = rows[0];
    el.innerHTML = `<div class="rt-col" style="gap:4px">
      <span class="checkin-badge">${last.status === "aman" ? RT.icon.get("check", 15) + " Saya aman" : RT.icon.get("sos", 15) + " Butuh bantuan"}</span>
      <span class="rt-faint" style="font-size:12px">${RT.fmt.waktu(last.created_at)}</span>
      ${rows.length > 1 ? `<span class="rt-faint" style="font-size:11.5px">${rows.length} check-in tercatat</span>` : ""}
    </div>`;
  } catch (e) { document.getElementById("keluarga-info").textContent = "Belum ada data check-in."; }
}

function placeUser() {
  if (!navigator.geolocation) return;
  navigator.geolocation.getCurrentPosition(
    (p) => {
      const lat = p.coords.latitude, lon = p.coords.longitude;
      userPos = { lat, lon };
      if (userMarker) userMarker.setLatLng([lat, lon]);
      else userMarker = L.marker([lat, lon]).addTo(map).bindPopup("Posisi Anda");
      document.getElementById("loc-status").textContent = "lokasi terdeteksi";
    },
    () => { document.getElementById("loc-status").textContent = "izin lokasi belum aktif"; },
    { timeout: 8000 }
  );
}

// Sesuaikan viewport peta ke data + posisi user
document.getElementById("btn-fit").addEventListener("click", () => {
  RT.map.fitToPoints(map, gempaLayer, userPos);
});

// Refresh manual -> lewati cache
document.getElementById("dash-refresh").addEventListener("click", async () => {
  const btn = document.getElementById("dash-refresh");
  btn.disabled = true;
  try {
    await Promise.all([
      loadStatus(),
      RT.api.fresh("/gempa/terbaru?limit=100", { auth: false }).then(() => loadGempa()),
      loadPesisir(), loadKeluarga(),
    ]);
    RT.fmt.toast("Dashboard dimuat ulang", "sukses");
  } catch (e) { RT.fmt.toast("Gagal: " + e.message, "error"); }
  finally { btn.disabled = false; }
});

// Realtime notifikasi
RT.notif.start((msg) => {
  if (msg.tipe === "gempa.baru") {
    const d = msg.data;
    RT.fmt.toast("Gempa baru " + RT.fmt.mag(d.magnitudo) + " " + (d.lokasi || ""), "peringatan");
    loadGempa();
  }
  if (msg.tipe === "bencana") { loadStatus(); loadPesisir(); }
});

placeUser();
loadStatus();
loadGempa();
loadPesisir();
loadKeluarga();
setInterval(() => { loadStatus(); loadGempa(); }, 60000);
