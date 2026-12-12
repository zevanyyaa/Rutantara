// Utilitas format Bahasa Indonesia (waktu WIB/WITA/WIT/UTC, magnitudo, jarak).
const F = (window.RT = window.RT || {}).fmt = {};

const TZ = { WIB: "Asia/Jakarta", WITA: "Asia/Makassar", WIT: "Asia/Jayapura", UTC: "UTC" };
const BULAN = ["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"];

// Deteksi zona waktu otomatis dari perangkat (WIB/WITA/WIT), lalu fallback offset.
F.detectTz = function () {
  try {
    const zone = (Intl.DateTimeFormat().resolvedOptions().timeZone || "").toLowerCase();
    if (/(jakarta|pontianak)/.test(zone)) return "WIB";
    if (/(makassar|ujung_pandang)/.test(zone)) return "WITA";
    if (/jayapura/.test(zone)) return "WIT";
    const offset = -new Date().getTimezoneOffset() / 60;
    if (offset >= 6.5 && offset < 7.5) return "WIB";
    if (offset >= 7.5 && offset < 8.5) return "WITA";
    if (offset >= 8.5 && offset < 9.5) return "WIT";
  } catch (e) { /* abaikan */ }
  return "UTC";
};

F.autoTz = F.detectTz();
F.tzMode = localStorage.getItem("rt_tz") || "AUTO";
F.tz = F.tzMode === "AUTO" ? F.autoTz : F.tzMode;
F.setTz = function (tz) {
  F.tzMode = tz || "AUTO";
  if (F.tzMode === "AUTO") localStorage.removeItem("rt_tz");
  else localStorage.setItem("rt_tz", F.tzMode);
  F.tz = F.tzMode === "AUTO" ? F.autoTz : F.tzMode;
};

F.waktu = function (iso, tz) {
  if (!iso) return "-";
  const d = new Date(iso);
  const tzname = TZ[tz || F.tz] || TZ.WIB;
  try {
    const parts = new Intl.DateTimeFormat("id-ID", {
      timeZone: tzname, day: "2-digit", month: "numeric", year: "numeric",
      hour: "2-digit", minute: "2-digit", hour12: false,
    }).formatToParts(d);
    const o = {}; parts.forEach((p) => (o[p.type] = p.value));
    return `${parseInt(o.day)} ${BULAN[parseInt(o.month) - 1]} ${o.year} ${o.hour}:${o.minute} ${(tz || F.tz).toUpperCase()}`;
  } catch (e) { return d.toLocaleString("id-ID"); }
};

F.relatif = function (iso) {
  if (!iso) return "-";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "baru saja";
  if (diff < 3600) return `${Math.floor(diff / 60)} menit lalu`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} jam lalu`;
  return `${Math.floor(diff / 86400)} hari lalu`;
};

F.mag = function (m) { return m == null ? "-" : "M" + Number(m).toFixed(1); };
F.jarak = function (km) {
  if (km == null) return "-";
  return km < 1 ? `${Math.round(km * 1000)} m` : `${Number(km).toFixed(1)} km`;
};
F.durasi = function (sec) {
  if (sec == null) return "-";
  const s = Math.round(sec);
  if (s < 60) return `${s} detik`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} menit`;
  return `${Math.floor(m / 60)} jam ${m % 60} menit`;
};
F.durasiSampai = function (sec) {
  if (sec == null || sec <= 0) return "sekarang";
  const s = Math.round(sec);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), ss = s % 60;
  return (h ? `${h}j ` : "") + (m ? `${m}m ` : "") + `${ss}s`;
};

F.levelLabel = { biasa: "Biasa", waspada: "Waspada", besar: "Besar", darurat: "Darurat" };
F.levelClass = { biasa: "status-aman", waspada: "status-waspada", besar: "status-besar", darurat: "status-darurat" };

F.el = function (tag, attrs = {}, children = []) {
  const e = document.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => {
    if (k === "class") e.className = v;
    else if (k === "html") e.innerHTML = v;
    else if (k === "text") e.textContent = v;
    else if (k.startsWith("on") && typeof v === "function") e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  });
  (Array.isArray(children) ? children : [children]).forEach((c) => {
    if (c == null) return;
    e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  });
  return e;
};

F.toast = function (msg, jenis = "info") {
  let box = document.getElementById("rt-toast");
  if (!box) {
    box = document.createElement("div");
    box.id = "rt-toast";
    box.style.cssText = "position:fixed;bottom:16px;left:50%;transform:translateX(-50%);z-index:10000;display:flex;flex-direction:column;gap:8px;align-items:center";
    document.body.appendChild(box);
  }
  const colors = { info: "#175cd3", sukses: "#067647", error: "#b42318", peringatan: "#b54708" };
  const t = document.createElement("div");
  t.textContent = msg;
  t.style.cssText = `background:${colors[jenis] || colors.info};color:#fff;padding:10px 18px;border-radius:10px;box-shadow:0 4px 16px rgba(0,0,0,.2);font-size:14px;max-width:90vw`;
  box.appendChild(t);
  setTimeout(() => t.remove(), 4000);
};

F.skeleton = function (n = 3) {
  return Array.from({ length: n }).map(() => '<div class="skeleton" style="height:64px;margin-bottom:8px"></div>').join("");
};

F.empty = function (msg) {
  return `<div class="rt-empty">${msg || "Belum ada data."}</div>`;
};
