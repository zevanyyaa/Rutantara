// Cache titik aman & rute terakhir untuk akses offline.
RT.offline = {
  async cacheTitikAman(lat, lon) {
    try {
      const data = await RT.api.get(`/user/titik-aman/terdekat?lat=${lat}&lon=${lon}&limit=20`);
      localStorage.setItem("rt_titik_aman", JSON.stringify({ at: Date.now(), data }));
    } catch (e) {}
  },
  getTitikAman() { try { return JSON.parse(localStorage.getItem("rt_titik_aman")); } catch (e) { return null; } },
  cacheRoute(route) { localStorage.setItem("rt_route", JSON.stringify({ at: Date.now(), route })); },
  getRoute() { try { return JSON.parse(localStorage.getItem("rt_route")); } catch (e) { return null; } },
};

// Prefetch saat ada posisi
if (navigator.geolocation) {
  navigator.geolocation.getCurrentPosition((p) => {
    RT.offline.cacheTitikAman(p.coords.latitude, p.coords.longitude);
  }, () => {}, { timeout: 8000 });
}
