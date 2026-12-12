// Komponen UI bersama: header, tema, footer, toggle waktu.
RT.ui = RT.ui || {};

RT.ui.initTheme = function () {
  const saved = localStorage.getItem("rt_theme");
  if (saved === "dark") document.documentElement.classList.add("dark");
};
RT.ui.toggleTheme = function () {
  const dark = document.documentElement.classList.toggle("dark");
  localStorage.setItem("rt_theme", dark ? "dark" : "light");
};

RT.ui.brandSVG = `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12h4l2.2-6 3.4 12 2.6-9 2 3h6" /></svg>`;

// Logo baru: gambar PNG (versi terang + versi gelap). Versi gelap dipilih lewat class ".dark".
RT.ui.brandLogoHTML = function () {
  return `<img class="rt-logo-img rt-logo-light" src="/app/shared/img/rutantara-icon.png" alt="" aria-hidden="true">` +
    `<img class="rt-logo-img rt-logo-dark" src="/app/shared/img/rutantara-icon-dark.png" alt="" aria-hidden="true">`;
};

// CSS kecil untuk logo, disuntik dari sini supaya app.build.css tidak perlu di-build ulang.
// Hanya berlaku untuk ".rt-brand-logo" (navbar), halaman login/register/admin tidak terpengaruh.
RT.ui.injectBrandStyle = function () {
  if (document.getElementById("rt-brand-logo-style")) return;
  const st = document.createElement("style");
  st.id = "rt-brand-logo-style";
  st.textContent =
    ".rt-brand-mark.rt-brand-logo{width:auto!important;height:auto!important;background:transparent!important;" +
    "box-shadow:none!important;border-radius:0!important;display:inline-flex!important;align-items:center}" +
    ".rt-logo-img{height:30px;width:auto;display:block}" +
    ".rt-logo-dark{display:none}" +
    ".dark .rt-logo-light{display:none}" +
    ".dark .rt-logo-dark{display:block}";
  document.head.appendChild(st);
};
RT.ui.injectBrandStyle();

RT.ui.brandHTML = function (href) {
  return `<a href="${href || "/app/public/index.html"}" class="rt-brand" style="text-decoration:none">
    <span class="rt-brand-mark rt-brand-logo">${RT.ui.brandLogoHTML()}</span><span>Rutantara</span>
  </a>`;
};

RT.ui.disclaimerHTML = function () {
  return `<span class="rt-disclaimer">${RT.icon.get("alert")} Rutantara bukan sistem peringatan resmi. Rujukan: ` +
    `<a href="https://www.bmkg.go.id" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">BMKG</a> & ` +
    `<a href="https://bnpb.go.id" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">BNPB</a> & <a href="https://magma.esdm.go.id" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">PVMBG/MAGMA</a>.</span>`;
};

RT.ui.creditsHTML = function () {
  return "Sumber data: ISC, USGS, EMSC, BMKG, PVMBG/MAGMA. Rutantara &copy; 2026.";
};

RT.ui.footer = function (target) {
  const el = document.querySelector(target || ".rt-footer");
  if (!el) return;
  el.innerHTML = `<div>${RT.ui.creditsHTML()}</div><div style="margin-top:10px">${RT.ui.disclaimerHTML()}</div>`;
};

// Kontrol zona waktu yang rapi: ikon jam + select tanpa panah browser.
RT.ui.tzSelectHTML = function () {
  const arrow = '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 9 6 6 6-6"/></svg>';
  const clock = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M12 8v4l3 2"/></svg>';
  const auto = (window.RT && RT.fmt && RT.fmt.autoTz) || "WIB";
  const mode = (window.RT && RT.fmt && RT.fmt.tzMode) || "AUTO";
  const opts = [["AUTO", `Otomatis (${auto})`], ["WIB", "WIB"], ["WITA", "WITA"], ["WIT", "WIT"], ["UTC", "UTC"]];
  return `<span class="rt-select" title="Zona waktu tampilan">${clock}` +
    `<select id="rt-tz" aria-label="Zona waktu">` +
    opts.map(([v, l]) => `<option value="${v}"${v === mode ? " selected" : ""}>${l}</option>`).join("") +
    `</select>${arrow}</span>`;
};

RT.ui.tzSelector = function () {
  const sel = document.getElementById("rt-tz");
  if (!sel) return;
  sel.value = RT.fmt.tzMode || "AUTO";
  sel.addEventListener("change", () => { RT.fmt.setTz(sel.value); location.reload(); });
};

RT.ui.navbar = function (items) {
  return `<nav class="rt-navbar">
    <div class="rt-container rt-row" style="justify-content:space-between;width:100%">
      ${RT.ui.brandHTML()}
      <div class="rt-nav-links">
        ${(items || []).map((i) => `<a href="${i.href}">${i.label}</a>`).join("")}
        ${RT.ui.tzSelectHTML()}
        <button class="rt-btn rt-btn-ghost rt-btn-sm" onclick="RT.ui.toggleTheme()" title="Mode gelap">${RT.icon.get("moon")}</button>
      </div>
    </div>
  </nav>`;
};

RT.ui.skeletonCards = function (n) {
  return Array.from({ length: n }).map(() => "").join("");
};
