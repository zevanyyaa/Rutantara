// Halaman lapor gempa dirasakan.
RT.ui.initTheme();
if (!RT.auth.require()) throw new Error("auth");
document.getElementById("navbar").innerHTML = RT.ui.navbar([{ href: "/app/user/index.html", label: "Beranda" }]);
RT.ui.footer();
RT.ui.tzSelector();

let coords = { lat: null, lon: null };
document.getElementById("btn-lokasi").addEventListener("click", () => {
  navigator.geolocation.getCurrentPosition(
    (p) => { coords = { lat: p.coords.latitude, lon: p.coords.longitude }; RT.fmt.toast("Lokasi ditambahkan", "sukses"); },
    (e) => RT.fmt.toast("Gagal lokasi: " + e.message, "error")
  );
});

document.getElementById("form-lapor").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = document.getElementById("msg");
  try {
    await RT.api.post("/user/lapor", {
      jenis: "merasakan",
      intensitas: document.getElementById("intensitas").value || null,
      wilayah: document.getElementById("wilayah").value || null,
      deskripsi: document.getElementById("deskripsi").value || null,
      lat: coords.lat,
      lon: coords.lon,
    });
    msg.textContent = "Laporan terkirim. Terima kasih!";
    RT.fmt.toast("Laporan terkirim", "sukses");
    document.getElementById("form-lapor").reset();
  } catch (e) { msg.textContent = "Gagal: " + e.message; RT.fmt.toast(e.message, "error"); }
});
