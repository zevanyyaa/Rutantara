// Peta Leaflet yang dikunci ke Indonesia.
// Gunakan `var` agar tidak bentrok dengan deklarasi `const RT` di api.js.
var RT = window.RT || (window.RT = {});
RT.map = {};

const IDN_BOUNDS = [[-11.5, 94.5], [6.5, 141.5]];
const IDN_CENTER = [-2.5, 118.0];

RT.map.create = function (elId, opts = {}) {
  const map = L.map(elId, {
    center: opts.center || IDN_CENTER,
    zoom: opts.zoom || 5,
    minZoom: opts.minZoom ?? 5,
    maxBounds: IDN_BOUNDS,
    maxBoundsViscosity: 1.0,
    worldCopyJump: false,
    zoomControl: true,
  });
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "&copy; OpenStreetMap",
  }).addTo(map);
  map.options.rtGeoLayer = L.layerGroup().addTo(map);
  // Tampilan awal selalu pas dengan wilayah Indonesia (tidak ikut India/Filipina).
  if (opts.fit !== false) map.fitBounds(IDN_BOUNDS, { padding: [12, 12] });
  return map;
};

// Sesuaikan viewport ke kumpulan titik + posisi user, dengan batas wajar.
RT.map.fitToPoints = function (map, layer, extra = null, opts = {}) {
  const pts = [];
  if (layer) layer.eachLayer((l) => { if (l.getLatLng) pts.push(l.getLatLng()); });
  if (extra && extra.lat != null && extra.lon != null) pts.push(L.latLng(extra.lat, extra.lon));
  if (!pts.length) { map.fitBounds(IDN_BOUNDS, { padding: [12, 12] }); return; }
  map.fitBounds(L.latLngBounds(pts), {
    padding: opts.padding || [36, 36],
    maxZoom: opts.maxZoom || 7,
  });
};

RT.map.fitIndonesia = function (map) {
  map.fitBounds(IDN_BOUNDS, { padding: [12, 12] });
};

RT.map.loadBoundary = async function (map) {
  try {
    const geo = await RT.api.get("/batas", { auth: false });
    L.geoJSON(geo, { style: { color: "#0c6e5e", weight: 1, fillOpacity: 0.03 } }).addTo(map);
  } catch (e) { /* diamkan */ }
};

RT.map.markerColor = function (level) {
  return { biasa: "#067647", waspada: "#b54708", besar: "#c4320a", darurat: "#b42318" }[level] || "#0c6e5e";
};

RT.map.gempaCircle = function (map, g, onClick) {
  const color = RT.map.markerColor(RT.map.levelForMag(g.magnitudo));
  const r = Math.max(4, (g.magnitudo || 1) * 2.4);
  const c = L.circleMarker([g.lat, g.lon], {
    radius: r, color, fillColor: color, fillOpacity: 0.6, weight: 1,
  }).addTo(map);
  c.bindPopup(
    `<strong>${RT.fmt.mag(g.magnitudo)}</strong><br>${g.lokasi || g.wilayah || "-"}<br>` +
    `Kedalaman: ${g.kedalaman_km ?? "-"} km<br>` +
    `${g.potensi_tsunami ? "<b style='color:#b42318'>${RT.icon.get('alert')} " + g.potensi_tsunami + "</b><br>" : ""}` +
    `<small>${RT.fmt.waktu(g.waktu_utc)} • ${g.sumber}</small>`
  );
  if (onClick) c.on("click", () => onClick(g));
  return c;
};

RT.map.levelForMag = function (mag) {
  if (mag >= 7.0) return "darurat";
  if (mag >= 6.0) return "besar";
  if (mag >= 5.0) return "waspada";
  return "biasa";
};

RT.map.userMarker = function (map, lat, lon) {
  return L.marker([lat, lon]).addTo(map).bindPopup("Posisi Anda");
};

RT.map.drawRoute = function (map, geojson) {
  return L.geoJSON(geojson, { style: { color: "#0c6e5e", weight: 5, opacity: 0.85 } }).addTo(map);
};
