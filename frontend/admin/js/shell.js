// Kerangka admin: sidebar, routing halaman, pemuatan page script.
RT.ui.initTheme();
if (!RT.auth.require()) throw new Error("auth");
if (!RT.auth.isStaff()) { location.href = "/app/public/login.html"; throw new Error("forbidden"); }

// Ikon SVG garis (Lucide-style) — konsisten & profesional, bukan emoji.
const svg = (paths) =>
  `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" ` +
  `stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;

const ICONS = {
  overview: svg('<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>'),
  "peta-live": svg('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/>'),
  bencana: svg('<path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 9v5M12 17h.01"/>'),
  alert: svg('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>'),
  laporan: svg('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>'),
  arsip: svg('<rect x="3" y="4" width="18" height="4" rx="1"/><path d="M5 8v11a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8M10 12h4"/>'),
  analitik: svg('<path d="M3 3v18h18"/><path d="m7 15 4-5 3 3 5-7"/>'),
  sumber: svg('<path d="M21 12a9 9 0 0 1-15 6.7L3 16"/><path d="M3 21v-5h5"/><path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M21 3v5h-5"/>'),
  simulasi: svg('<circle cx="12" cy="12" r="9"/><path d="m10 8 6 4-6 4V8Z"/>'),
  pengguna: svg('<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>'),
  instansi: svg('<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M9 21v-4h6v4M8 7h.01M12 7h.01M16 7h.01M8 11h.01M12 11h.01M16 11h.01"/>'),
  "titik-aman": svg('<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>'),
  zona: svg('<path d="m12 2 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 17l9 5 9-5"/>'),
  integrasi: svg('<path d="M12 2v4M12 18v4M4.9 4.9l2.8 2.8M16.3 16.3l2.8 2.8M2 12h4M18 12h4M4.9 19.1l2.8-2.8M16.3 7.7l2.8-2.8"/><circle cx="12" cy="12" r="3"/>'),
  audit: svg('<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3 6h.01M3 12h.01M3 18h.01"/>'),
  "kesehatan-sistem": svg('<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21l7.8-7.5 1-1a5.5 5.5 0 0 0 0-7.9Z"/>'),
  pengaturan: svg('<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>'),
};

const MENU = [
  { id: "overview", label: "Overview", page: "overview", eyebrow: "Dashboard" },
  { id: "peta-live", label: "Peta Live", page: "peta-live", eyebrow: "Monitoring" },
  { id: "bencana", label: "Bencana", page: "bencana", eyebrow: "Operasi" },
  { id: "alert", label: "Alert", page: "alert", eyebrow: "Operasi" },
  { id: "laporan", label: "Laporan warga", page: "laporan", eyebrow: "Operasi" },
  { id: "arsip", label: "Arsip", page: "arsip", eyebrow: "Data" },
  { id: "analitik", label: "Analitik", page: "analitik", eyebrow: "Data" },
  { id: "sumber", label: "Sumber", page: "sumber", eyebrow: "Data" },
  { id: "simulasi", label: "Simulasi", page: "simulasi", eyebrow: "Latihan" },
  // Admin saja
  { id: "pengguna", label: "Pengguna", page: "pengguna", admin: true, eyebrow: "Manajemen" },
  { id: "instansi", label: "Instansi", page: "instansi", admin: true, eyebrow: "Manajemen" },
  { id: "titik-aman", label: "Titik Aman", page: "titik-aman", admin: true, eyebrow: "Manajemen" },
  { id: "zona", label: "Zona", page: "zona", admin: true, eyebrow: "Manajemen" },
  { id: "integrasi", label: "Integrasi", page: "integrasi", admin: true, eyebrow: "Sistem" },
  { id: "audit", label: "Audit", page: "audit", admin: true, eyebrow: "Sistem" },
  { id: "kesehatan-sistem", label: "Kesehatan", page: "kesehatan-sistem", admin: true, eyebrow: "Sistem" },
  { id: "pengaturan", label: "Pengaturan", page: "pengaturan", admin: true, eyebrow: "Sistem" },
];

const user = RT.store.user;
const initials = (user?.nama || "A").trim().split(/\s+/).map((s) => s[0]).slice(0, 2).join("").toUpperCase();
document.getElementById("whoami-avatar").textContent = initials || "A";
document.getElementById("whoami").innerHTML =
  `<strong style="font-size:13.5px">${user?.nama || "Admin"}</strong><br><span class="rt-muted" style="font-size:12px">${user?.role || ""}</span>`;
RT.ui.footer();
RT.ui.tzSelector();

// Bangun sidebar dengan grup
const menuEl = document.getElementById("menu");
const groups = {};
MENU.forEach((m) => {
  if (m.admin && user.role !== "admin") return;
  const g = m.admin ? "Administrasi" : "Operasional";
  (groups[g] = groups[g] || []).push(m);
});
Object.entries(groups).forEach(([gname, items]) => {
  const sec = document.createElement("div");
  sec.className = "rt-nav-section";
  sec.textContent = gname;
  menuEl.appendChild(sec);
  items.forEach((m) => {
    const a = document.createElement("a");
    a.href = "#" + m.id;
    a.className = "nav-link";
    a.dataset.id = m.id;
    a.innerHTML = `<span class="ico">${ICONS[m.id] || ""}</span><span>${m.label}</span>`;
    menuEl.appendChild(a);
  });
});

document.getElementById("logout").addEventListener("click", (e) => { e.preventDefault(); RT.auth.logout(); });

const toggle = document.getElementById("toggle-sidebar");
if (window.innerWidth <= 800) toggle.style.display = "inline-flex";
toggle.addEventListener("click", () => document.getElementById("sidebar").classList.toggle("open"));

async function loadPage(id) {
  const menu = MENU.find((m) => m.id === id) || MENU[0];
  if (menu.admin && user.role !== "admin") return loadPage("overview");
  document.querySelectorAll("#menu a.nav-link").forEach((a) => a.classList.toggle("active", a.dataset.id === menu.id));
  document.getElementById("page-title").textContent = menu.label;
  document.getElementById("page-eyebrow").textContent = menu.eyebrow || "Rutantara";
  document.getElementById("sidebar").classList.remove("open");
  const content = document.getElementById("page-content");
  content.innerHTML = '<div class="skeleton" style="height:400px"></div>';
  try {
    const res = await fetch(`/app/admin/pages/${menu.page}.html`);
    content.innerHTML = await res.text();
    await loadScript(`/app/admin/js/${menu.page}.js`);
    if (window.RT_PAGE && window.RT_PAGE.init) window.RT_PAGE.init();
  } catch (e) {
    content.innerHTML = `<div class="rt-empty"><div class="rt-empty-icon">${RT.icon.get("alert")}</div>Gagal memuat halaman: ${e.message}</div>`;
  }
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    window.RT_PAGE = null;
    const s = document.createElement("script");
    s.src = src + "?v=" + Date.now();
    s.onload = resolve;
    s.onerror = () => reject(new Error("script gagal: " + src));
    document.body.appendChild(s);
  });
}

window.addEventListener("hashchange", () => loadPage(location.hash.replace("#", "") || "overview"));
loadPage(location.hash.replace("#", "") || "overview");
