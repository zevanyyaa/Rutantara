// Manajemen notifikasi push (VAPID) & fullscreen darurat.
RT.alert = {};

RT.alert.enablePush = async function () {
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    RT.fmt.toast("Perangkat tidak mendukung push", "peringatan"); return;
  }
  try {
    const perm = await Notification.requestPermission();
    if (perm !== "granted") { RT.fmt.toast("Izin notifikasi ditolak", "peringatan"); return; }
    const config = await RT.api.get("/user/push/config", { noCache: true });
    const vapid = config.vapid_public_key || window.RT_VAPID_PUBLIC_KEY;
    if (!vapid) { RT.fmt.toast("Kunci VAPID belum diset", "peringatan"); return; }
    await navigator.serviceWorker.register("/sw.js");
    const reg = await navigator.serviceWorker.ready;
    const sub = await reg.pushManager.getSubscription() || await reg.pushManager.subscribe({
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
  } catch (error) {
    RT.fmt.toast("Gagal mengaktifkan notifikasi: " + error.message, "error");
  }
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
  // alasan includes family member names typed by users: escape before innerHTML.
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const div = document.createElement("div");
  div.id = "darurat-fs";
  div.className = "darurat-fullscreen";
  div.innerHTML = `
    <div class="darurat-badge">${RT.icon.get("alert", 18)} DARURAT</div>
    <div class="darurat-judul">${esc(sb.judul || "Gempa besar")}</div>
    <div class="darurat-pesan">${esc(sb.pesan)}${sb.alasan ? `<br><strong>${esc(sb.alasan)}</strong>` : ""}</div>
    <div class="darurat-actions">
      <a class="rt-btn rt-btn-primary" href="/app/user/rute.html">${RT.icon.get("route")} Rute evakuasi</a>
      <a class="rt-btn rt-btn-danger" href="tel:112">${RT.icon.get("phone")} Hubungi 112</a>
      <button class="rt-btn" type="button" data-tutup>Tutup</button>
    </div>
    <div class="darurat-guide">
      <section>
        <h3>Yang harus dilakukan</h3>
        <ol>
          <li>Lindungi kepala & leher, berlindung di bawah meja kokoh.</li>
          <li>Jauhi jendela, kaca, dan bangunan rapuh.</li>
          <li>Matikan kompor/listrik bila aman dilakukan.</li>
          <li>Jika di pesisir, segera menuju tempat tinggi menjauhi pantai.</li>
          <li>Ikuti arahan BMKG & petugas; jangan kembali sebelum dinyatakan aman.</li>
        </ol>
      </section>
      <section>
        <h3>Yang harus dibawa</h3>
        <ol>
          <li>Tas darurat: air minum, makanan, dan obat pribadi.</li>
          <li>Senter, radio baterai, powerbank, dan kabel pengisi.</li>
          <li>Dokumen penting serta daftar kontak darurat.</li>
          <li>Pakaian hangat, masker, dan perlengkapan kebersihan.</li>
          <li>Kunci, dompet, dan barang berharga yang mudah dibawa.</li>
        </ol>
      </section>
    </div>
  `;
  div.querySelector("[data-tutup]").addEventListener("click", () => div.remove());
  document.body.appendChild(div);
};
