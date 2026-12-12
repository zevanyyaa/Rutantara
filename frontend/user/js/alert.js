// Manajemen notifikasi push (VAPID) & fullscreen darurat.
RT.alert = {};

RT.alert.enablePush = async function () {
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    RT.fmt.toast("Perangkat tidak mendukung push", "peringatan"); return;
  }
  const reg = await navigator.serviceWorker.register("/app/pwa/sw.js");
  const vapid = window.RT_VAPID_PUBLIC_KEY || "";
  if (!vapid) { RT.fmt.toast("Kunci VAPID belum diset", "peringatan"); return; }
  const perm = await Notification.requestPermission();
  if (perm !== "granted") { RT.fmt.toast("Izin notifikasi ditolak", "peringatan"); return; }
  const sub = await reg.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(vapid),
  });
  const j = sub.toJSON();
  await RT.api.post("/user/push/subscribe", {
    endpoint: j.endpoint,
    keys: { p256dh: j.keys.p256dh, auth: j.keys.auth },
    user_agent: navigator.userAgent,
  });
  RT.fmt.toast("Notifikasi push aktif", "sukses");
};

function urlBase64ToUint8Array(base64String) {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(base64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

// Mode darurat fullscreen
RT.uitriggerDarurat = function (sb) {
  if (document.getElementById("darurat-fs")) return;
  const div = document.createElement("div");
  div.id = "darurat-fs";
  div.className = "darurat-fullscreen";
  div.innerHTML = `
    <div style="font-size:28px;font-weight:900;color:#b42318">${RT.icon.get("alert", 26)} DARURAT</div>
    <div style="font-size:20px;font-weight:700">${sb.judul || "Gempa besar"}</div>
    <div>${sb.pesan || ""}</div>
    <ul style="text-align:left;max-width:340px">
      <li>Lindungi kepala, menjauhi bangunan & kaca.</li>
      <li>Jika di pesisir, segera menuju tempat tinggi.</li>
      <li>Ikuti arahan BMKG & petugas.</li>
    </ul>
    <a class="rt-btn rt-btn-primary" href="/app/user/rute.html">${RT.icon.get("route")} Rute evakuasi</a>
    <a class="rt-btn rt-btn-danger" href="tel:112">${RT.icon.get("phone")} Hubungi 112</a>
    <button class="rt-btn" onclick="this.parentElement.remove()">Tutup</button>
  `;
  document.body.appendChild(div);
};
