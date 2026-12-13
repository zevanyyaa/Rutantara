// Komponen UI bersama: header, tema, footer, toggle waktu.
RT.ui = RT.ui || {};

RT.ui.initTheme = function () {
  const dark = document.documentElement.classList.contains("dark");
  document.querySelectorAll("[data-theme-toggle]").forEach((button) => button.setAttribute("aria-pressed", String(dark)));
};
RT.ui.toggleTheme = function () {
  const dark = document.documentElement.classList.toggle("dark");
  try { localStorage.setItem("rt_theme", dark ? "dark" : "light"); } catch {}
  document.querySelectorAll("[data-theme-toggle]").forEach((button) => button.setAttribute("aria-pressed", String(dark)));
};
// CSP has no 'unsafe-inline' for scripts, so toggles use this listener instead of onclick.
document.addEventListener("click", (ev) => { if (ev.target.closest("[data-theme-toggle]")) RT.ui.toggleTheme(); });

RT.ui.brandSVG = `<img class="rt-logo rt-logo-light" src="/app/shared/img/logo.png?v=1" alt="" width="40" height="32" /><img class="rt-logo rt-logo-dark" src="/app/shared/img/logo-dark.png?v=1" alt="" width="40" height="32" />`;

RT.ui.brandHTML = function (href) {
  return `<a href="${href || "/"}" class="rt-brand" style="text-decoration:none">
    <span class="rt-brand-mark">${RT.ui.brandSVG}</span><span>Rutantara</span>
  </a>`;
};

RT.ui.disclaimerHTML = function () {
  return `<span class="rt-disclaimer">${RT.icon.get("alert")} Rutantara bukan sistem peringatan resmi. Rujukan: ` +
    `<a href="https://www.bmkg.go.id" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">BMKG</a> & ` +
    `<a href="https://bnpb.go.id" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">BNPB</a> & <a href="https://magma.esdm.go.id" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">PVMBG/MAGMA</a>.</span>`;
};

RT.ui.creditsHTML = function () {
  return "Sumber data: ISC, USGS, BMKG, PVMBG/MAGMA. Rutantara &copy; 2026.";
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
  const links = (items || []).map((item) => {
    const current = item.href === location.pathname ? ' aria-current="page"' : "";
    return `<a href="${item.href}"${current}>${item.label}</a>`;
  }).join("");
  return `<nav class="rt-navbar" aria-label="Navigasi utama">
    <div class="rt-container rt-nav-frame">
      ${RT.ui.brandHTML()}
      <button type="button" class="rt-btn rt-nav-toggle" aria-controls="rt-nav-links" aria-expanded="false">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>
        Menu
      </button>
      <div class="rt-nav-links" id="rt-nav-links">
        ${links}
        <div class="rt-nav-preferences">
          ${RT.ui.tzSelectHTML()}
          <button class="rt-btn rt-btn-ghost rt-btn-sm" type="button" data-theme-toggle
                  aria-label="Tema gelap" aria-pressed="${document.documentElement.classList.contains("dark")}">${RT.icon.get("moon")}</button>
        </div>
      </div>
    </div>
  </nav>`;
};

document.addEventListener("click", (event) => {
  const toggle = event.target.closest(".rt-nav-toggle");
  if (toggle) {
    toggle.setAttribute("aria-expanded", String(toggle.getAttribute("aria-expanded") === "false"));
    return;
  }
  const link = event.target.closest(".rt-nav-links a");
  const opened = document.querySelector('.rt-nav-toggle[aria-expanded="true"]');
  if (opened && (link || !event.target.closest(".rt-navbar"))) {
    opened.setAttribute("aria-expanded", "false");
    if (link && document.activeElement === link && opened.getClientRects().length) {
      const section = link.hash && link.pathname === location.pathname &&
        document.getElementById(link.hash.slice(1));
      if (section) {
        section.tabIndex = -1;
        section.focus({preventScroll: true});
      } else {
        opened.focus({preventScroll: true});
      }
    }
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !event.target.closest(".rt-navbar")) return;
  const toggle = document.querySelector('.rt-nav-toggle[aria-expanded="true"]');
  if (toggle && toggle.getClientRects().length) {
    toggle.setAttribute("aria-expanded", "false");
    toggle.focus();
  }
});

RT.ui.skeletonCards = function (n) {
  return Array.from({ length: n }).map(() => "").join("");
};

RT.ui.feedback = function (element, message, state = "info") {
  element.dataset.state = state;
  element.hidden = false;
  element.textContent = message;
};

RT.ui.pending = function (button, { keepFocus = false } = {}) {
  const wasDisabled = button.disabled;
  if (keepFocus) button.setAttribute("aria-disabled", "true");
  else button.disabled = true;
  button.setAttribute("aria-busy", "true");
  return () => {
    if (keepFocus) button.removeAttribute("aria-disabled");
    else button.disabled = wasDisabled;
    button.removeAttribute("aria-busy");
  };
};
