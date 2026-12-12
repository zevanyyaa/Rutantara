// Halaman lapor gempa dirasakan.
RT.ui.initTheme();
if (!RT.auth.require()) throw new Error("auth");
document.getElementById("navbar").innerHTML = RT.ui.navbar([{ href: "/app/user/index.html", label: "Beranda" }]);
RT.ui.footer();
RT.ui.tzSelector();

const msg = document.getElementById("msg");
const locationButton = document.getElementById("btn-lokasi");
let coords = { lat: null, lon: null };
locationButton.addEventListener("click", () => {
  if (!navigator.geolocation) {
    RT.ui.feedback(msg, "GPS tidak tersedia. Isi nama wilayah untuk melengkapi laporan.", "warning");
    return;
  }
  const finish = RT.ui.pending(locationButton);
  RT.ui.feedback(msg, "Mencari lokasi perangkat…");
  navigator.geolocation.getCurrentPosition(
    (p) => {
      coords = { lat: p.coords.latitude, lon: p.coords.longitude };
      RT.ui.feedback(msg, "Lokasi perangkat ditambahkan.", "success");
      finish();
    },
    () => {
      RT.ui.feedback(msg, "Lokasi belum dapat diambil. Anda tetap bisa mengisi wilayah dan mengirim laporan.", "warning");
      finish();
    },
    {timeout:12000}
  );
});

document.getElementById("form-lapor").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const finish = RT.ui.pending(ev.currentTarget.querySelector("button[type=submit]"));
  RT.ui.feedback(msg, "Mengirim laporan…");
  try {
    await RT.api.post("/user/lapor", {
      jenis: "merasakan",
      intensitas: document.getElementById("intensitas").value || null,
      wilayah: document.getElementById("wilayah").value || null,
      deskripsi: document.getElementById("deskripsi").value || null,
      lat: coords.lat,
      lon: coords.lon,
    });
    RT.ui.feedback(msg, "Laporan terkirim dan menunggu verifikasi.", "success");
    coords = { lat: null, lon: null };
    document.getElementById("form-lapor").reset();
  } catch (e) { RT.ui.feedback(msg, "Laporan gagal dikirim. " + e.message, "error"); }
  finally { finish(); }
});
