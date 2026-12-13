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

if (user.wilayah_tugas) document.getElementById("dash-wilayah").textContent = user.wilayah_tugas;

function escapeText(v) { return String(v??"").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function levelForMag(m) { return RT.map.levelForMag(m); }

function setStatus(s) {
  const sb = s.status_bencana || {};
  const level = sb.level || "biasa";
  const card = document.getElementById("status-card");
  const active=!!sb.bencana_id;
  card.className = "rt-card status-card rt-col " + (active ? (RT.fmt.levelClass[level] || "status-unknown") : "status-unknown");
  const badge = document.getElementById("status-level");
  badge.textContent = active ? (RT.fmt.levelLabel[level] || "Pemantauan") : "Pemantauan";
  badge.className = "rt-badge" + (active && level !== "biasa" ? (" level level-" + level) : " rt-badge-soft-neutral");
  document.getElementById("status-title").textContent = active ? (sb.judul || "Kejadian tercatat") : "Belum ada bencana aktif tercatat";
  document.getElementById("status-sub").textContent = active ? (sb.pesan || "") : "Ikuti informasi resmi BMKG, PVMBG, dan petugas setempat.";
  document.getElementById("status-time").textContent = "Diperiksa " + RT.fmt.waktu(new Date().toISOString());
  const meta = [];
  if (sb.magnitudo != null) meta.push(`<span class="rt-pill">${RT.fmt.mag(sb.magnitudo)}</span>`);
  if (sb.jarak_km != null) meta.push(`<span class="rt-pill">${RT.fmt.jarak(sb.jarak_km)} dari Anda</span>`);
  if (s.rute) meta.push(`<span class="rt-pill">Rute: ${escapeText(s.rute.tujuan)}</span>`);
  if (Array.isArray(s.keluarga_terdampak) && s.keluarga_terdampak.length) meta.push(`<span class="rt-pill">Keluarga terdampak: ${s.keluarga_terdampak.length}</span>`);
  document.getElementById("status-meta").innerHTML = meta.join("");
  if ((s.alert_aktif || level === "darurat") && window.RT.uitriggerDarurat) {
    RT.uitriggerDarurat({ ...sb, alasan: s.alert_alasan, keluarga: s.keluarga_terdampak });
  }
}

async function loadStatus() {
  try {
    const s = await RT.api.get("/user/status");
    setStatus(s);
    if (s.rute) {
      document.getElementById("route-info").innerHTML = `
        <div class="rt-col" style="gap:4px">
          <strong style="font-size:14px">${escapeText(s.rute.tujuan)}</strong>
          <span class="rt-row" style="gap:6px;flex-wrap:wrap">
            <span class="rt-pill">${RT.fmt.durasi(s.rute.durasi_detik)}</span>
            <span class="rt-pill">${RT.fmt.jarak(s.rute.jarak_m / 1000)}</span>
          </span>
          <a class="rt-btn rt-btn-sm" href="/app/user/rute.html" style="align-self:flex-start;margin-top:4px">Lihat rute lengkap</a>
        </div>`;
    } else {
      document.getElementById("route-info").textContent = (s.status_bencana?.level === "besar" || s.status_bencana?.level === "darurat") ? "Belum ada jalur lokal yang lolos validasi. Ikuti petugas/rambu evakuasi." : "Belum ada bencana aktif yang tercatat. Gunakan Cari jalur evakuasi untuk melihat pilihan titik terdaftar.";
    }
  } catch {
    document.getElementById("status-card").className="rt-card status-card status-unknown rt-col";
    const badge=document.getElementById("status-level");
    badge.className="rt-badge rt-badge-soft-warning";
    badge.textContent="Sumber tidak tersedia";
    document.getElementById("status-title").textContent="Status wilayah belum tersedia";
    document.getElementById("status-sub").textContent="Periksa koneksi atau buka informasi resmi BMKG dan PVMBG.";
    document.getElementById("status-meta").replaceChildren();
    document.getElementById("status-time").textContent="Pemeriksaan gagal";
    document.getElementById("route-info").textContent="Status rute terbaru tidak tersedia.";
  }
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
          return `<tr>
            <td class="rt-num" style="white-space:nowrap;color:var(--rt-muted)">${RT.fmt.waktu(g.waktu_utc)}</td>
            <td><span class="rt-badge level level-${lvl}">${RT.fmt.mag(g.magnitudo)}</span> <span style="font-size:11px;color:var(--rt-muted)">${RT.fmt.levelLabel[lvl]}</span></td>
            <td style="max-width:280px" class="rt-cell-location">${escapeText(g.lokasi || "-")}</td>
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

// Checkpoint utama: titik acuan untuk alert wilayah, rute, dan status keluarga.
async function loadCheckpoint() {
  const box = document.getElementById("status-checkpoint");
  let u = RT.store.user || {};
  try { u = await RT.api.get("/user/me"); RT.store.user = u; } catch (e) { /* pakai cache lokal */ }
  const ok = Number.isFinite(Number(u.lat)) && Number.isFinite(Number(u.lon));
  box.innerHTML = ok
    ? `<span class="rt-pill">Checkpoint utama: ${Number(u.lat).toFixed(4)}, ${Number(u.lon).toFixed(4)}</span>` +
      `<button class="rt-btn rt-btn-sm" type="button" id="btn-checkpoint">Tampilkan alamat saya</button>` +
      `<a class="rt-btn rt-btn-sm" href="/app/user/profil.html">Alamat</a>`
    : `<span class="rt-badge rt-badge-soft-warning">Checkpoint utama belum diisi — alert wilayah belum aktif</span>` +
      `<button class="rt-btn rt-btn-sm rt-btn-primary" type="button" id="btn-checkpoint">Tampilkan alamat saya</button>`;
  document.getElementById("btn-checkpoint").addEventListener("click", setCheckpoint);
}

async function setCheckpoint() {
  if (!navigator.geolocation) { RT.fmt.toast("Perangkat tidak mendukung geolokasi", "error"); return; }
  const btn = document.getElementById("btn-checkpoint");
  const finish = RT.ui.pending(btn, { keepFocus: true });
  try {
    const pos = await new Promise((resolve, reject) =>
      navigator.geolocation.getCurrentPosition(
        resolve,
        (e) => reject(new Error(e.message || "izin lokasi ditolak")),
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
      )
    );
    const u = await RT.api.put("/user/me", { lat: pos.coords.latitude, lon: pos.coords.longitude });
    RT.store.user = { ...(RT.store.user || {}), ...u };
    userPos = { lat: u.lat, lon: u.lon };
    if (userMarker) userMarker.setLatLng([u.lat, u.lon]);
    else userMarker = L.marker([u.lat, u.lon]).addTo(map).bindPopup("Checkpoint utama Anda");
    document.getElementById("loc-status").textContent = "checkpoint utama tersimpan";
    RT.fmt.toast("Checkpoint utama disimpan: " + Number(u.lat).toFixed(4) + ", " + Number(u.lon).toFixed(4), "sukses");
    await loadCheckpoint();
    loadStatus();
  } catch (e) { RT.fmt.toast("Gagal menyimpan lokasi: " + e.message, "error"); }
  finally { finish(); }
}

// Sesuaikan viewport peta ke data + posisi user
document.getElementById("btn-fit").addEventListener("click", () => {
  RT.map.fitToPoints(map, gempaLayer, userPos);
});

// Refresh manual -> lewati cache
document.getElementById("dash-refresh").addEventListener("click", async () => {
  const btn = document.getElementById("dash-refresh");
  if (btn.hasAttribute("aria-busy")) return;
  const finish = RT.ui.pending(btn, {keepFocus:true});
  try {
    await Promise.all([
      loadStatus(),
      RT.api.fresh("/gempa/terbaru?limit=100", { auth: false }).then(() => loadGempa()),
      loadPesisir(), loadKeluarga(),
    ]);
    RT.fmt.toast("Dashboard dimuat ulang", "sukses");
  } catch (e) { RT.fmt.toast("Gagal: " + e.message, "error"); }
  finally { finish(); }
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
loadCheckpoint();
loadStatus();
loadGempa();
loadPesisir();
loadKeluarga();
setInterval(() => { loadStatus(); loadGempa(); }, 60000);
