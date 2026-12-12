// Klien API Rutantara: refresh token otomatis + CACHE (stale-while-revalidate)
// + fallback offline. Tujuan: tidak menembak API terus-menerus; kalau API down,
// data terakhir tetap tampil dari cache.
var RT = window.RT || (window.RT = {});

RT.API_BASE = window.RT_API_BASE || "/api/v1";

/* ============================================================
   STORE (auth session)
   ============================================================ */
RT.store = {
  get(key) { try { return JSON.parse(localStorage.getItem(key)); } catch (e) { return null; } },
  set(key, val) { localStorage.setItem(key, JSON.stringify(val)); },
  del(key) { localStorage.removeItem(key); },
  get access() { return this.get("rt_access"); },
  set access(v) { v ? this.set("rt_access", v) : this.del("rt_access"); },
  get refresh() { return this.get("rt_refresh"); },
  set refresh(v) { v ? this.set("rt_refresh", v) : this.del("rt_refresh"); },
  get user() { return this.get("rt_user"); },
  set user(v) { v ? this.set("rt_user", v) : this.del("rt_user"); },
  clear() {
    this.del("rt_access"); this.del("rt_refresh"); this.del("rt_user");
    if (RT.cache) RT.cache.clear();
  },
};

/* ============================================================
   CACHE — TTL per endpoint, dedup request, persist localStorage
   ============================================================ */
RT.cache = (() => {
  const BLOB_KEY = "rt_cache_v1";
  const MAX_ENTRIES = 80;
  const mem = new Map();        // key -> { v, t (ms), ttl }
  const inflight = new Map();   // key -> Promise (dedup)
  let loaded = false;
  let saveTimer = null;

  // Kebijakan TTL (ms) per pola path (path tanpa prefix /api/v1)
  const MIN = 60e3, HOUR = 3600e3;
  const POLICIES = [
    [/^\/batas/, 24 * HOUR],
    [/^\/gempa\/terbaru/, 45e3],
    [/^\/gempa\/stats/, 10 * MIN],
    [/^\/gempa\?/, 5 * MIN],
    [/^\/gempa\//, 3 * MIN],
    [/^\/sumber\/status/, 60e3],
    [/^\/user\/status/, 45e3],
    [/^\/user\/pesisir\/status/, 30e3],
    [/^\/user\/rute\/aman/, 2 * MIN],
    [/^\/user\/titik-aman/, 10 * MIN],
    [/^\/user\/riwayat/, 2 * MIN],
    [/^\/user\/me/, 5 * MIN],
    [/^\/user\/konsen/, 5 * MIN],
    [/^\/admin\/dashboard/, 45e3],
    [/^\/admin\/live/, 10e3],
    [/^\/admin\/bencana/, 30e3],
    [/^\/admin\/alert/, 30e3],
    [/^\/admin\/laporan/, 30e3],
    [/^\/admin\/titik-aman/, 5 * MIN],
    [/^\/admin\/zona/, 5 * MIN],
    [/^\/admin\/users/, 60e3],
    [/^\/admin\/audit/, 60e3],
    [/^\/admin\/sumber/, 60e3],
    [/^\/health/, 30e3],
    [/^\/integrasi\/gempa/, 60e3],
  ];
  const DEFAULT_TTL = 60e3;

  function ttlFor(path) {
    for (const [re, ttl] of POLICIES) if (re.test(path)) return ttl;
    return DEFAULT_TTL;
  }

  function load() {
    if (loaded) return;
    loaded = true;
    try {
      const raw = localStorage.getItem(BLOB_KEY);
      if (!raw) return;
      const obj = JSON.parse(raw);
      const now = Date.now();
      for (const [k, e] of Object.entries(obj || {})) {
        if (e && typeof e.t === "number" && now - e.t < Math.max(e.ttl, 24 * HOUR)) mem.set(k, e);
      }
    } catch (e) { /* cache rusak -> abaikan */ }
  }

  function persist() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      try {
        if (mem.size > MAX_ENTRIES) {
          const arr = [...mem.entries()].sort((a, b) => a[1].t - b[1].t);
          while (arr.length > MAX_ENTRIES) { const [k] = arr.shift(); mem.delete(k); }
        }
        const obj = {};
        for (const [k, e] of mem.entries()) obj[k] = e;
        localStorage.setItem(BLOB_KEY, JSON.stringify(obj));
      } catch (e) { /* quota penuh -> abaikan */ }
    }, 400);
  }

  function get(key) {
    load();
    const e = mem.get(key);
    if (!e) return null;
    const age = Date.now() - e.t;
    if (age > 24 * HOUR) { mem.delete(key); return null; }  // hard expire 24 jam
    return { value: e.v, fresh: age < e.ttl, age };
  }

  function set(key, value, ttl) {
    load();
    mem.set(key, { v: value, t: Date.now(), ttl: ttl || DEFAULT_TTL });
    persist();
  }

  function drop(key) { load(); mem.delete(key); persist(); }

  function clear() {
    load(); mem.clear();
    try { localStorage.removeItem(BLOB_KEY); } catch (e) {}
  }

  function invalidateSegment(path, extra = []) {
    load();
    const seg = "/" + (path.replace(/^\//, "").split(/[/?]/)[0] || "");
    const targets = [seg, ...extra];
    for (const key of [...mem.keys()]) {
      const p = key.replace(/^GET /, "");
      if (targets.some((t) => p.startsWith(t))) mem.delete(key);
    }
    persist();
  }

  function stats() {
    load();
    return { entries: mem.size, inflight: inflight.size };
  }

  return { ttlFor, get, set, drop, clear, invalidateSegment, inflight, stats, _policies: POLICIES };
})();

/* ============================================================
   STATUS KONEKSI (indikator offline)
   ============================================================ */
RT.conn = {
  online: true,
  _listeners: [],
  on(cb) { this._listeners.push(cb); },
  _emit() { this._listeners.forEach((cb) => { try { cb(this.online); } catch (e) {} }); },
  set(online) {
    if (this.online === online) return;
    this.online = online;
    this._emit();
    pill(online);
  },
};

function pill(online) {
  if (RT.api && RT.api.statusPill === false) return;
  let el = document.getElementById("rt-conn-pill");
  if (online) { if (el) el.remove(); return; }
  if (el) return;
  el = document.createElement("div");
  el.id = "rt-conn-pill";
  el.style.cssText =
    "position:fixed;left:14px;bottom:14px;z-index:99998;display:flex;align-items:center;gap:8px;" +
    "background:#2a2925;color:#f0eee6;padding:8px 14px;border-radius:10px;font:600 12.5px/1.2 " +
    "'IBM Plex Mono',monospace;box-shadow:0 8px 24px rgba(0,0,0,.25);border:1px solid #4a4740";
  el.innerHTML = '<span style="width:8px;height:8px;border-radius:50%;background:#e5a13c;display:inline-block"></span>' +
    'API tidak terhubung — menampilkan data tersimpan';
  document.body.appendChild(el);
}

/* ============================================================
   API
   ============================================================ */
RT.api = {
  retries: 1,          // retry network error
  _offlineShown: false,

  _isNetworkError(err) {
    return err instanceof TypeError || /fetch|network|Failed to fetch/i.test(String(err && err.message));
  },

  async _rawFetch(path, opts) {
    const h = { ...opts.headers };
    if (opts.body !== undefined && !(opts.body instanceof FormData)) h["Content-Type"] = "application/json";
    if (opts.auth && RT.store.access) h.Authorization = "Bearer " + RT.store.access;
    return fetch(RT.API_BASE + path, {
      method: opts.method,
      headers: h,
      cache: opts.method === "GET" ? "no-store" : "default",
      body: opts.body === undefined ? undefined : (opts.body instanceof FormData ? opts.body : JSON.stringify(opts.body)),
    });
  },

  async _fetchWithRetry(path, opts) {
    let lastErr = null;
    for (let attempt = 0; attempt <= this.retries; attempt++) {
      try {
        return await this._rawFetch(path, opts);
      } catch (err) {
        lastErr = err;
        if (!this._isNetworkError(err) || attempt === this.retries) break;
        await new Promise((r) => setTimeout(r, 700 * (attempt + 1)));
      }
    }
    throw lastErr;
  },

  // Ambil data baru dari jaringan (untuk GET). Bila gagal & ada cache -> pakai cache.
  async _fetchFresh(key, path, opts) {
    const run = (async () => {
      try {
        let res = await this._fetchWithRetry(path, opts);
        if (res.status === 401 && opts.auth && RT.store.refresh && !path.startsWith("/auth/")) {
          const ok = await this.refreshToken();
          if (ok) res = await this._fetchWithRetry(path, opts);
        }
        if (!res.ok) {
          let detail = res.statusText;
          try { const j = await res.json(); detail = j.detail || j.error || detail; } catch (e) {}
          const err = new Error(detail); err.status = res.status;
          // 5xx / 429: fallback ke cache bila ada (API "ga konek")
          if ((res.status >= 500 || res.status === 429) && opts._stale) {
            RT.conn.set(false);
            return opts._stale.value;
          }
          if (res.status >= 500 || res.status === 429) RT.conn.set(false);
          throw err;
        }
        RT.conn.set(true);
        let value;
        if (res.status === 204) value = null;
        else {
          const ct = res.headers.get("content-type") || "";
          value = ct.includes("application/json") ? await res.json() : await res.text();
        }
        RT.cache.set(key, value, RT.cache.ttlFor(path));
        return value;
      } catch (err) {
        if (this._isNetworkError(err)) {
          RT.conn.set(false);
          if (opts._stale) return opts._stale.value;   // offline -> data tersimpan
        }
        throw err;
      } finally {
        RT.cache.inflight.delete(key);
      }
    })();
    RT.cache.inflight.set(key, run);
    return run;
  },

  async request(path, { method = "GET", body, headers = {}, auth = true, raw = false, noCache = false } = {}) {
    method = method.toUpperCase();
    const safetyLive = /^\/user\/(rute\/aman|pesisir\/status|status|titik-aman)(?:[/?]|$)/.test(path);
    const cacheable = method === "GET" && !raw && !noCache && !safetyLive;
    const key = "GET " + path;

    if (cacheable) {
      const entry = RT.cache.get(key);
      if (entry && entry.fresh) return entry.value;               // 1) cache segar: tanpa network
      const pending = RT.cache.inflight.get(key);
      if (entry && !pending) {                                    // 2) stale: balas instan, refresh di belakang
        this._fetchFresh(key, path, { method, headers, auth, _stale: entry }).catch(() => {});
        return entry.value;
      }
      if (pending) return pending;                                // 3) dedup: request yang sama sedang jalan
      try {
        return await this._fetchFresh(key, path, { method, headers, auth, _stale: entry || undefined });
      } catch (err) {
        if (entry) return entry.value;                            // 4) gagal total -> cache terakhir
        throw err;
      }
    }

    // ---- Mutasi / raw: langsung network, lalu invalidate cache terkait ----
    try {
      let res = await this._fetchWithRetry(path, { method, body, headers, auth });
      if (res.status === 401 && auth && RT.store.refresh && !path.startsWith("/auth/")) {
        const ok = await this.refreshToken();
        if (ok) res = await this._fetchWithRetry(path, { method, body, headers, auth });
      }
      if (!res.ok) {
        let detail = res.statusText;
        try { const j = await res.json(); detail = j.detail || j.error || detail; } catch (e) {}
        const err = new Error(detail); err.status = res.status; throw err;
      }
      RT.conn.set(true);
      // Invalidasi cache: segmen path sama + data turunan yang biasa berubah
      const extra = path.startsWith("/admin/") ? ["/gempa/terbaru", "/gempa/stats", "/sumber/status", "/user/status"] : [];
      RT.cache.invalidateSegment(path, extra);
      if (raw) return res;
      if (res.status === 204) return null;
      const ct = res.headers.get("content-type") || "";
      return ct.includes("application/json") ? await res.json() : await res.text();
    } catch (err) {
      if (this._isNetworkError(err)) RT.conn.set(false);
      throw err;
    }
  },

  get(p, o) { return this.request(p, { ...o, method: "GET" }); },
  post(p, body, o) { return this.request(p, { ...o, method: "POST", body }); },
  put(p, body, o) { return this.request(p, { ...o, method: "PUT", body }); },
  patch(p, body, o) { return this.request(p, { ...o, method: "PATCH", body }); },
  del(p, o) { return this.request(p, { ...o, method: "DELETE" }); },

  // Paksa ambil data terbaru (lewati cache) — untuk tombol "Muat ulang".
  fresh(p, o) { return this.request(p, { ...o, method: "GET", noCache: true }); },

  async refreshToken() {
    try {
      const res = await fetch(RT.API_BASE + "/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: RT.store.refresh }),
      });
      if (!res.ok) { RT.store.clear(); return false; }
      const data = await res.json();
      RT.store.access = data.access_token;
      RT.store.refresh = data.refresh_token;
      return true;
    } catch (e) { RT.conn.set(false); return false; }
  },
};

/* ============================================================
   AUTH
   ============================================================ */
RT.auth = {
  async login(email, password) {
    const data = await RT.api.post("/auth/login", { email, password }, { auth: false });
    RT.store.access = data.access_token;
    RT.store.refresh = data.refresh_token;
    await RT.auth.loadUser();
    return RT.store.user;
  },
  async register(email, password, nama, telepon) {
    return RT.api.post("/auth/register", { email, password, nama, telepon }, { auth: false });
  },
  async loadUser() {
    const u = await RT.api.get("/user/me");
    RT.store.user = u;
    return u;
  },
  logout() { RT.store.clear(); location.href = "/app/public/login.html"; },
  require(role) {
    const u = RT.store.user;
    if (!u) { location.href = "/app/public/login.html"; return false; }
    if (role && u.role !== role && !(role === "staff" && ["petugas", "admin"].includes(u.role))) {
      location.href = "/app/public/login.html"; return false;
    }
    return true;
  },
  isStaff() { const u = RT.store.user; return u && ["petugas", "admin"].includes(u.role); },
};
