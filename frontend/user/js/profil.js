// Profil: data pribadi, kontak darurat, konsen & privasi.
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

async function load() {
  try {
    const u = await RT.api.get("/user/me");
    RT.store.user = u;
    document.getElementById("nama").value = u.nama || "";
    document.getElementById("email").value = u.email || "";
    document.getElementById("telepon").value = u.telepon || "";
    document.getElementById("alamat").value = u.alamat || "";
    document.getElementById("lat").value = u.lat ?? "";
    document.getElementById("lon").value = u.lon ?? "";
    document.getElementById("kdn").value = u.kontak_darurat_nama || "";
    document.getElementById("kdt").value = u.kontak_darurat_telepon || "";

    document.getElementById("st-role").textContent = u.role || "-";
    document.getElementById("st-pesisir").textContent = u.is_pesisir ? "Pesisir" : "Daratan";

    const konsen = await RT.api.get("/user/konsen");
    const map = Object.fromEntries(konsen.map((k) => [k.jenis, k.disetujui]));
    document.getElementById("k-lokasi").checked = !!map.lokasi;
    document.getElementById("k-lokasi-b").checked = !!map.lokasi_bencana;
    document.getElementById("k-push").checked = !!map.alert_push;
  } catch (e) { RT.fmt.toast(e.message, "error"); }
}

document.getElementById("btn-lokasi").addEventListener("click", async () => {
  if (!navigator.geolocation) { RT.fmt.toast("Perangkat tidak mendukung geolokasi", "error"); return; }
  const btn = document.getElementById("btn-lokasi");
  const finish = RT.ui.pending(btn);
  try {
    const pos = await new Promise((resolve, reject) =>
      navigator.geolocation.getCurrentPosition(
        resolve,
        (e) => reject(new Error(e.message || "izin lokasi ditolak")),
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
      )
    );
    document.getElementById("lat").value = pos.coords.latitude;
    document.getElementById("lon").value = pos.coords.longitude;
    const u = await RT.api.put("/user/me", { lat: pos.coords.latitude, lon: pos.coords.longitude });
    RT.store.user = u;
    RT.fmt.toast("Checkpoint utama disimpan. Alert wilayah dan rute memakai titik ini.", "sukses");
  } catch (e) { RT.fmt.toast("Gagal menyimpan lokasi: " + e.message, "error"); }
  finally { finish(); }
});

document.getElementById("form-profil").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const feedback = document.getElementById("profil-feedback");
  const finish = RT.ui.pending(ev.currentTarget.querySelector("button[type=submit]"));
  RT.ui.feedback(feedback, "Menyimpan…");
  try {
    await RT.api.put("/user/me", {
      nama: document.getElementById("nama").value,
      telepon: document.getElementById("telepon").value,
      alamat: document.getElementById("alamat").value,
      lat: document.getElementById("lat").value === "" ? null : document.getElementById("lat").valueAsNumber,
      lon: document.getElementById("lon").value === "" ? null : document.getElementById("lon").valueAsNumber,
    });
    RT.ui.feedback(feedback, "Profil tersimpan.", "success");
    load();
  } catch (e) { RT.ui.feedback(feedback, "Profil gagal disimpan. " + e.message, "error"); }
  finally { finish(); }
});

document.getElementById("form-kontak").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const feedback = document.getElementById("kontak-feedback");
  const finish = RT.ui.pending(ev.currentTarget.querySelector("button[type=submit]"));
  RT.ui.feedback(feedback, "Menyimpan…");
  try {
    await RT.api.put("/user/kontak", {
      kontak_darurat_nama: document.getElementById("kdn").value,
      kontak_darurat_telepon: document.getElementById("kdt").value,
    });
    RT.ui.feedback(feedback, "Kontak darurat tersimpan.", "success");
  } catch (e) { RT.ui.feedback(feedback, "Kontak gagal disimpan. " + e.message, "error"); }
  finally { finish(); }
});

document.getElementById("btn-push").addEventListener("click", () => RT.alert.enablePush());

document.getElementById("btn-simpan-konsen").addEventListener("click", async () => {
  try {
    const items = [
      ["lokasi", "k-lokasi"], ["lokasi_bencana", "k-lokasi-b"], ["alert_push", "k-push"],
    ];
    for (const [jenis, id] of items) {
      await RT.api.post("/user/konsen", { jenis, disetujui: document.getElementById(id).checked });
    }
    RT.fmt.toast("Konsen tersimpan", "sukses");
  } catch (e) { RT.fmt.toast("Gagal: " + e.message, "error"); }
});

document.getElementById("btn-hapus").addEventListener("click", async () => {
  if (!confirm("Hapus akun secara permanen? Tindakan ini tidak bisa dibatalkan.")) return;
  try {
    await RT.api.del("/auth/akun");
    RT.store.clear();
    RT.fmt.toast("Akun dihapus.", "sukses");
    setTimeout(() => (location.href = "/"), 1200);
  } catch (e) { RT.fmt.toast("Gagal: " + e.message, "error"); }
});

load();
