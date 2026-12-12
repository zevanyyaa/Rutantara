// Family control: workspace keluarga + berbagi lokasi berkala + status bencana.
RT.ui.initTheme();
if (!RT.auth.require()) throw new Error("auth");
document.getElementById("navbar").innerHTML = RT.ui.navbar([
  { href: "/app/user/index.html", label: "Beranda" },
  { href: "/app/user/riwayat.html", label: "Riwayat" },
  { href: "/app/user/keluarga.html", label: "Keluarga" },
  { href: "/app/user/profil.html", label: "Profil" },
]);
RT.ui.footer();
RT.ui.tzSelector();

const KONSEN_LOKASI = "lokasi_keluarga";
const KEY_AKTIF = "rt_keluarga_aktif";
const KEY_KONSEN = "rt_konsen_lokasi_keluarga";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
  { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
));

const state = {
  daftar: [],
  aktifId: null,
  detail: null,
  konsen: false,
  map: null,
  layer: null,
  timer: null,
  busy: false,
};

const autoKey = (id) => `rt_keluarga_auto_${id}`;
const lastKey = (id) => `rt_keluarga_last_share_${id}`;

/* ============================================================
   LOAD & RENDER
   ============================================================ */
async function loadDaftar() {
  state.daftar = await RT.api.fresh("/user/keluarga");
  const pilih = $("ws-pilih");
  pilih.innerHTML = state.daftar
    .map((k) => `<option value="${k.id}">${esc(k.nama)}</option>`)
    .join("");

  if (!state.daftar.length) {
    state.aktifId = null;
    state.detail = null;
    $("onboarding").hidden = false;
    $("workspace").hidden = true;
    $("family-stats").style.display = "none";
    return;
  }

  $("onboarding").hidden = true;
  $("workspace").hidden = false;
  $("family-stats").style.display = "";
  const saved = localStorage.getItem(KEY_AKTIF);
  const dipilih = state.daftar.find((k) => k.id === saved) || state.daftar[0];
  state.aktifId = dipilih.id;
  pilih.value = state.aktifId;
  await loadDetail();
}

async function loadDetail() {
  if (!state.aktifId) return;
  const [detail, konsenRows] = await Promise.all([
    RT.api.fresh(`/user/keluarga/${state.aktifId}`),
    RT.api.fresh("/user/konsen").catch(() => []),
  ]);
  state.detail = detail;
  state.konsen = state.konsen || !!(konsenRows || []).find(
    (k) => k.jenis === KONSEN_LOKASI && k.disetujui
  );
  localStorage.setItem(KEY_AKTIF, detail.id);
  localStorage.setItem(KEY_KONSEN, state.konsen ? "1" : "");
  renderWorkspace();
  renderAnggota();
  renderTabelLokasi();
  renderMap();
  syncAuto();
}

function renderWorkspace() {
  const d = state.detail;
  if (!d) return;
  $("ws-nama").textContent = d.nama;
  $("ws-kode").textContent = d.kode_undangan;
  $("ws-peran").textContent = d.peran_saya === "owner" ? "Pemilik" : "Anggota";
  $("ws-interval").textContent = d.berbagi_otomatis
    ? `Kirim otomatis tiap ${d.interval_jam} jam`
    : "Kirim otomatis dimatikan pemilik";

  $("st-anggota").textContent = d.jumlah_anggota;
  $("st-terdampak").textContent = d.jumlah_terdampak;
  $("st-waspada").textContent = d.jumlah_waspada ?? 0;
  $("st-tanpa-kabar").textContent = d.jumlah_tanpa_kabar ?? 0;

  $("chk-konsen").checked = state.konsen;

  const owner = d.peran_saya === "owner";
  $("owner-panel").hidden = !owner;
  if (owner) {
    $("set-nama").value = d.nama;
    $("set-interval").value = String(d.interval_jam);
    $("set-auto").checked = d.berbagi_otomatis;
  }
}

function chip(text, jenis) {
  return `<span class="status-chip ${jenis}">${esc(text)}</span>`;
}

const LEVEL_BERAT = new Set(["besar", "darurat"]);
function chipBencana(level) {
  const label = RT.fmt.levelLabel[level] || level;
  return LEVEL_BERAT.has(level)
    ? chip(`Terdampak ${label}`, "bahaya")
    : chip(`Waspada ${label}`, "waspada");
}

function renderAnggota() {
  const d = state.detail;
  const list = $("anggota-list");
  if (!d.anggota.length) {
    list.innerHTML = RT.fmt.empty("Belum ada anggota.");
    return;
  }
  list.innerHTML = d.anggota.map((a) => {
    const l = a.lokasi;
    let status = chip("Belum berbagi lokasi", "netral");
    let detail = "Lokasi belum pernah dikirim.";
    if (l) {
      detail = `Diperbarui ${RT.fmt.relatif(l.diperbarui_pada)}`;
      if (!l.aktif) {
        status = chip("Berbagi berhenti", "netral");
      } else if (l.bencana.ada) {
        status = chipBencana(l.bencana.level);
        detail = `${esc(l.bencana.judul || "Bencana aktif")} · ${RT.fmt.jarak(l.bencana.jarak_km)}`;
        if (l.bencana.potensi_tsunami) detail += " · potensi tsunami";
      } else {
        status = chip("Aman", "aman");
        detail = `Diperbarui ${RT.fmt.relatif(l.diperbarui_pada)} · tidak ada bencana aktif`;
      }
    }
    const initial = esc((a.nama || "?").trim().charAt(0).toUpperCase());
    const peran = a.peran === "owner"
      ? `<span class="rt-faint" style="font-size:11.5px">pemilik</span>` : "";
    const bisaKeluarkan = !a.adalah_saya && d.peran_saya === "owner" && a.peran !== "owner";
    const bisaKeluar = a.adalah_saya && d.peran_saya !== "owner";
    let aksi = "";
    if (bisaKeluarkan) {
      aksi = `<button class="rt-btn rt-btn-sm" data-kick="${a.id}" data-nama="${esc(a.nama)}">Keluarkan</button>`;
    } else if (bisaKeluar) {
      aksi = `<button class="rt-btn rt-btn-sm" data-kick="${a.id}" data-nama="${esc(a.nama)}">Keluar</button>`;
    }
    return `<div class="member-row">
      <span class="member-avatar">${initial}</span>
      <div class="member-main">
        <div class="rt-row" style="gap:7px;flex-wrap:wrap">
          <b>${esc(a.nama)}${a.adalah_saya ? " (Anda)" : ""}</b>${peran}${status}
        </div>
        <span class="rt-muted" style="font-size:12.5px">${detail}</span>
      </div>
      <div class="member-actions">${aksi}</div>
    </div>`;
  }).join("");
}

function renderTabelLokasi() {
  const d = state.detail;
  const wrap = $("tabel-lokasi");
  if (!d || !d.anggota.length) {
    wrap.innerHTML = RT.fmt.empty("Belum ada anggota.");
    return;
  }
  const anggota = [...d.anggota].sort((a, b) => {
    if (!a.lokasi) return 1;
    if (!b.lokasi) return -1;
    return new Date(b.lokasi.diperbarui_pada) - new Date(a.lokasi.diperbarui_pada);
  });
  const rows = anggota.map((a) => {
    const nama = `<b>${esc(a.nama)}</b>${a.adalah_saya ? ' <span class="rt-faint">(Anda)</span>' : ""}`;
    const l = a.lokasi;
    if (!l) {
      return `<tr>
        <td>${nama}</td>
        <td class="rt-faint">Belum pernah</td>
        <td class="rt-faint">-</td>
        <td>${chip("Belum berbagi", "netral")}</td>
        <td class="rt-faint">-</td>
      </tr>`;
    }
    let status = chip("Aman", "aman");
    if (!l.aktif) {
      status = chip("Berbagi berhenti", "netral");
    } else if (l.bencana.ada) {
      status = chipBencana(l.bencana.level);
    }
    const lat = Number(l.lat).toFixed(5);
    const lon = Number(l.lon).toFixed(5);
    const maps = `https://www.google.com/maps/search/?api=1&query=${lat},${lon}`;
    const rute = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
    return `<tr>
      <td>${nama}</td>
      <td>
        <span class="rt-muted" style="font-size:12.5px">${RT.fmt.relatif(l.diperbarui_pada)}</span><br>
        <span class="rt-faint" style="font-size:11.5px">${RT.fmt.waktu(l.diperbarui_pada)}</span>
      </td>
      <td><code style="font-size:12px">${lat}, ${lon}</code></td>
      <td>${status}</td>
      <td>
        <div class="rt-row" style="gap:6px;flex-wrap:nowrap">
          <a class="rt-btn rt-btn-sm" href="${maps}" target="_blank" rel="noopener">Buka peta</a>
          <a class="rt-btn rt-btn-sm" href="${rute}" target="_blank" rel="noopener">Rute</a>
        </div>
      </td>
    </tr>`;
  }).join("");
  wrap.innerHTML = `<table class="rt-table">
    <thead><tr>
      <th>Anggota</th><th>Terakhir diperbarui</th><th>Koordinat</th><th>Status wilayah</th><th>Peta</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

function ensureMap() {
  if (state.map) return;
  if (!window.L) return;
  state.map = RT.map.create("peta", { fit: false, zoom: 4 });
  state.layer = L.layerGroup().addTo(state.map);
}

function renderMap() {
  const d = state.detail;
  if (!d) return;
  ensureMap();
  if (!state.map || !state.layer) return;
  setTimeout(() => { try { state.map.invalidateSize(); } catch (e) {} }, 80);
  state.layer.clearLayers();
  let ada = 0;
  d.anggota.forEach((a) => {
    const l = a.lokasi;
    if (!l || !l.aktif) return;
    ada += 1;
    const warna = l.bencana.ada
      ? RT.map.markerColor(l.bencana.level)
      : "#067647";
    const m = L.circleMarker([l.lat, l.lon], {
      radius: 8, color: warna, fillColor: warna, fillOpacity: 0.85, weight: 2,
    }).addTo(state.layer);
    const bencana = l.bencana.ada
      ? `<br><b style="color:${warna}">Terdampak ${esc(RT.fmt.levelLabel[l.bencana.level] || l.bencana.level)}</b>`
      : "<br>Aman — tidak ada bencana aktif";
    m.bindPopup(
      `<strong>${esc(a.nama)}${a.adalah_saya ? " (Anda)" : ""}</strong>` +
      `${bencana}<br><small>Diperbarui ${RT.fmt.relatif(l.diperbarui_pada)}</small>`
    );
  });
  if (ada) RT.map.fitToPoints(state.map, state.layer, null, { maxZoom: 13 });
  else RT.map.fitIndonesia(state.map);
}

/* ============================================================
   KONSEN & BERBAGI LOKASI
   ============================================================ */
function setShareStatus(teks) {
  const el = $("share-status");
  if (el) el.textContent = teks || "";
}

function getPosition() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Perangkat tidak mendukung geolokasi"));
      return;
    }
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: true, timeout: 15000, maximumAge: 300000,
    });
  });
}

async function shareNow(auto) {
  if (!state.aktifId || !state.detail) return;
  if (!state.konsen) {
    RT.fmt.toast("Centang persetujuan berbagi lokasi terlebih dahulu.", "peringatan");
    $("chk-konsen").focus();
    return;
  }
  if (state.busy) return;
  state.busy = true;
  setShareStatus("Mengambil posisi…");
  try {
    const pos = await getPosition();
    const { latitude, longitude, accuracy } = pos.coords;
    await RT.api.post(`/user/keluarga/${state.aktifId}/lokasi`, {
      lat: latitude,
      lon: longitude,
      akurasi_m: accuracy == null ? null : Math.round(accuracy),
      sumber: auto ? "terjadwal" : "manual",
    });
    localStorage.setItem(lastKey(state.aktifId), String(Date.now()));
    setShareStatus(`Terakhir dibagikan ${RT.fmt.waktu(new Date().toISOString())}`);
    if (!auto) RT.fmt.toast("Lokasi berhasil dibagikan", "sukses");
    await loadDetail();
  } catch (e) {
    const msg = e && e.code === 1
      ? "Izin lokasi ditolak. Aktifkan izin lokasi di browser."
      : (e && e.message) || "Gagal mengambil/mengirim lokasi";
    setShareStatus(msg);
    RT.fmt.toast(msg, "error");
  } finally {
    state.busy = false;
  }
}

async function hentikanBerbagi() {
  if (!state.aktifId) return;
  try {
    await RT.api.del(`/user/keluarga/${state.aktifId}/lokasi`);
    stopTimer();
    localStorage.removeItem(autoKey(state.aktifId));
    $("chk-auto").checked = false;
    setShareStatus("Berbagi lokasi dihentikan.");
    RT.fmt.toast("Berbagi lokasi dihentikan", "info");
    await loadDetail();
  } catch (e) {
    RT.fmt.toast(e.message, "error");
  }
}

async function ubahKonsen(disetujui) {
  try {
    await RT.api.post("/user/konsen", { jenis: KONSEN_LOKASI, disetujui });
    state.konsen = disetujui;
    localStorage.setItem(KEY_KONSEN, disetujui ? "1" : "");
    if (disetujui) {
      RT.fmt.toast("Persetujuan tersimpan", "sukses");
      setShareStatus("Persetujuan aktif. Tekan “Bagikan sekarang”.");
    } else {
      stopTimer();
      localStorage.removeItem(autoKey(state.aktifId));
      $("chk-auto").checked = false;
      await hentikanBerbagi();
    }
  } catch (e) {
    $("chk-konsen").checked = !disetujui;
    RT.fmt.toast(e.message, "error");
  }
}

/* ============================================================
   TIMER KIRIM OTOMATIS
   ============================================================ */
function stopTimer() {
  if (state.timer) clearInterval(state.timer);
  state.timer = null;
}

function intervalMs() {
  const jam = Math.max(1, Number(state.detail?.interval_jam) || 3);
  return jam * 60 * 60 * 1000;
}

function syncAuto() {
  const d = state.detail;
  const chk = $("chk-auto");
  const sub = $("auto-sub");
  if (!d) return;
  const diizinkan = d.berbagi_otomatis;
  const tersimpan = localStorage.getItem(autoKey(d.id)) === "1";
  const aktif = diizinkan && tersimpan && state.konsen;
  chk.disabled = !diizinkan;
  chk.checked = aktif;
  sub.textContent = diizinkan
    ? `Lokasi dikirim otomatis tiap ${d.interval_jam} jam selama halaman terbuka.`
    : "Dimatikan oleh pemilik workspace. Anda masih bisa mengirim manual.";

  if (!aktif) { stopTimer(); return; }
  if (state.timer) return;
  const ms = intervalMs();
  const last = Number(localStorage.getItem(lastKey(d.id)) || 0);
  if (Date.now() - last >= ms) shareNow(true);
  state.timer = setInterval(() => shareNow(true), ms);
}

function aktifkanAuto(nyala) {
  const d = state.detail;
  if (!d) return;
  if (!nyala) {
    stopTimer();
    localStorage.removeItem(autoKey(d.id));
    return;
  }
  if (!state.konsen) {
    $("chk-auto").checked = false;
    RT.fmt.toast("Centang persetujuan lokasi terlebih dahulu.", "peringatan");
    $("chk-konsen").focus();
    return;
  }
  if (!d.berbagi_otomatis) {
    $("chk-auto").checked = false;
    RT.fmt.toast("Pemilik workspace mematikan kirim otomatis.", "peringatan");
    return;
  }
  localStorage.setItem(autoKey(d.id), "1");
  syncAuto();
}

/* ============================================================
   EVENT HANDLERS
   ============================================================ */
$("form-buat").addEventListener("submit", async (e) => {
  e.preventDefault();
  const nama = $("buat-nama").value.trim();
  if (!nama) return;
  try {
    const detail = await RT.api.post("/user/keluarga", {
      nama, interval_jam: Number($("buat-interval").value) || 3,
    });
    localStorage.setItem(KEY_AKTIF, detail.id);
    RT.fmt.toast("Workspace dibuat", "sukses");
    await loadDaftar();
  } catch (err) { RT.fmt.toast(err.message, "error"); }
});

$("form-gabung").addEventListener("submit", async (e) => {
  e.preventDefault();
  const kode = $("gabung-kode").value.trim().toUpperCase();
  if (!kode) return;
  try {
    const detail = await RT.api.post("/user/keluarga/gabung", { kode });
    localStorage.setItem(KEY_AKTIF, detail.id);
    RT.fmt.toast(`Bergabung ke ${detail.nama}`, "sukses");
    await loadDaftar();
  } catch (err) { RT.fmt.toast(err.message, "error"); }
});

$("ws-pilih").addEventListener("change", async (e) => {
  state.aktifId = e.target.value;
  stopTimer();
  try { await loadDetail(); } catch (err) { RT.fmt.toast(err.message, "error"); }
});

$("btn-kode").addEventListener("click", async () => {
  const kode = state.detail?.kode_undangan;
  if (!kode) return;
  try {
    await navigator.clipboard.writeText(kode);
    RT.fmt.toast("Kode undangan disalin: " + kode, "sukses");
  } catch (e) {
    RT.fmt.toast("Kode undangan: " + kode, "info");
  }
});

$("btn-share").addEventListener("click", () => shareNow(false));
$("btn-stop").addEventListener("click", hentikanBerbagi);
$("btn-refresh").addEventListener("click", async () => {
  try { await loadDetail(); RT.fmt.toast("Data diperbarui", "sukses"); }
  catch (e) { RT.fmt.toast(e.message, "error"); }
});
$("btn-peta-fit").addEventListener("click", () => {
  if (state.map && state.layer) RT.map.fitToPoints(state.map, state.layer, null, { maxZoom: 13 });
});
$("chk-konsen").addEventListener("change", (e) => ubahKonsen(e.target.checked));
$("chk-auto").addEventListener("change", (e) => aktifkanAuto(e.target.checked));

$("form-set").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.aktifId) return;
  try {
    await RT.api.put(`/user/keluarga/${state.aktifId}`, {
      nama: $("set-nama").value.trim(),
      interval_jam: Number($("set-interval").value) || 3,
      berbagi_otomatis: $("set-auto").checked,
    });
    RT.fmt.toast("Pengaturan disimpan", "sukses");
    await loadDetail();
  } catch (err) { RT.fmt.toast(err.message, "error"); }
});

$("form-anggota").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.aktifId) return;
  const email = $("anggota-email").value.trim();
  if (!email) return;
  try {
    await RT.api.post(`/user/keluarga/${state.aktifId}/anggota`, {
      email, nama: $("anggota-nama").value.trim() || null,
    });
    $("anggota-email").value = "";
    $("anggota-nama").value = "";
    RT.fmt.toast("Anggota ditambahkan", "sukses");
    await loadDetail();
  } catch (err) { RT.fmt.toast(err.message, "error"); }
});

$("anggota-list").addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-kick]");
  if (!btn || !state.aktifId) return;
  const nama = btn.getAttribute("data-nama") || "anggota ini";
  if (!confirm(`Keluarkan ${nama} dari workspace?`)) return;
  try {
    await RT.api.del(`/user/keluarga/${state.aktifId}/anggota/${btn.getAttribute("data-kick")}`);
    RT.fmt.toast("Anggota dikeluarkan", "info");
    await loadDetail();
  } catch (err) { RT.fmt.toast(err.message, "error"); }
});

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "visible" || !state.detail) return;
  const id = state.detail.id;
  if (localStorage.getItem(autoKey(id)) !== "1" || !state.konsen) return;
  const last = Number(localStorage.getItem(lastKey(id)) || 0);
  if (Date.now() - last >= intervalMs()) shareNow(true);
});

/* ============================================================
   CHECK-IN (fitur lama, tetap dipertahankan)
   ============================================================ */
async function doCheckin(status, lat, lon) {
  try {
    await RT.api.post("/user/checkin", {
      status, lat, lon,
      pesan: $("pesan").value || null,
    });
    RT.fmt.toast("Check-in tersimpan: " + status, "sukses");
    $("status-checkin").innerHTML =
      `Terakhir: <strong>${status}</strong> · ${RT.fmt.waktu(new Date().toISOString())}`;
    loadRiwayat();
  } catch (e) { RT.fmt.toast(e.message, "error"); }
}

function checkin(status) {
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      (p) => doCheckin(status, p.coords.latitude, p.coords.longitude),
      () => doCheckin(status, null, null),
      { timeout: 8000 }
    );
  } else doCheckin(status, null, null);
}

async function loadRiwayat() {
  try {
    const rows = await RT.api.get("/user/checkin");
    $("st-total").textContent = rows.length;
    const last = rows[0];
    const el = $("st-status");
    if (last) {
      el.textContent = last.status === "aman" ? "Aman" : "Butuh bantuan";
      $("status-checkin").innerHTML =
        `Terakhir: <strong>${last.status}</strong> · ${RT.fmt.waktu(last.created_at)}`;
    } else {
      el.textContent = "-";
    }
    $("riwayat").innerHTML = rows.length ? rows.map((c) => `
      <div class="tl-item">
        <span class="tl-dot" style="background:${c.status === "aman" ? "var(--rt-success)" : "var(--rt-danger)"};box-shadow:0 0 0 3px ${c.status === "aman" ? "var(--rt-success-soft)" : "var(--rt-danger-soft)"}"></span>
        <div class="tl-body">
          <strong style="font-size:13.5px">${c.status === "aman" ? "Saya aman" : "Butuh bantuan"}</strong>
          ${c.pesan ? `<span class="rt-muted" style="font-size:12.5px">${esc(c.pesan)}</span>` : ""}
        </div>
        <span class="tl-side rt-faint" style="font-size:11.5px">${RT.fmt.waktu(c.created_at)}</span>
      </div>`).join("") : RT.fmt.empty("Belum ada check-in.");
  } catch (e) {}
}

$("btn-aman").addEventListener("click", () => checkin("aman"));
$("btn-bantuan").addEventListener("click", () => checkin("butuh_bantuan"));

/* ============================================================
   INIT
   ============================================================ */
(async () => {
  try {
    await loadDaftar();
  } catch (e) {
    RT.fmt.toast("Gagal memuat keluarga: " + e.message, "error");
  }
  loadRiwayat();
})();
