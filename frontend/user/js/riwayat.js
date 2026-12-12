// Riwayat laporan & check-in — timeline + statistik ringkas.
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

function timeline(items, render) {
  if (!items.length) return RT.fmt.empty("Belum ada data.");
  return items.map((r) => `
    <div class="tl-item">
      <span class="tl-dot"></span>
      <div class="tl-body">${render(r)}</div>
    </div>`).join("");
}

async function load() {
  try {
    const [laporan, checkin] = await Promise.all([
      RT.api.get("/user/riwayat"),
      RT.api.get("/user/checkin"),
    ]);

    document.getElementById("st-lapor").textContent = laporan.length;
    document.getElementById("st-checkin").textContent = checkin.length;
    const semua = [...laporan.map((l) => l.waktu_lapor), ...checkin.map((c) => c.created_at)]
      .filter(Boolean).sort().reverse();
    document.getElementById("st-terakhir").textContent = semua.length ? RT.fmt.relatif(semua[0]) : "-";

    document.getElementById("riwayat").innerHTML = timeline(laporan, (r) => `
      <div class="rt-row" style="justify-content:space-between;gap:8px">
        <strong style="font-size:13.5px">${r.jenis}${r.intensitas ? " (" + r.intensitas + ")" : ""}</strong>
        <span class="rt-badge ${r.status === "terverifikasi" ? "rt-badge-soft-success" : r.status === "ditolak" ? "rt-badge-soft-danger" : "rt-badge-soft-warning"}">${r.status}</span>
      </div>
      ${r.deskripsi ? `<span class="rt-muted" style="font-size:12.5px">${r.deskripsi}</span>` : ""}
      <span class="rt-faint" style="font-size:11.5px">${r.wilayah || "tanpa wilayah"} · ${RT.fmt.waktu(r.waktu_lapor)}</span>
    `);

    document.getElementById("checkin").innerHTML = timeline(checkin, (c) => `
      <div class="rt-row" style="justify-content:space-between;gap:8px">
        <strong style="font-size:13.5px" class="checkin-badge">
          ${c.status === "aman" ? RT.icon.get("check", 15) + " Saya aman" : RT.icon.get("sos", 15) + " Butuh bantuan"}
        </strong>
        <span class="rt-faint" style="font-size:11.5px">${RT.fmt.waktu(c.created_at)}</span>
      </div>
      ${c.pesan ? `<span class="rt-muted" style="font-size:12.5px">${c.pesan}</span>` : ""}
    `);
  } catch (e) {
    document.getElementById("riwayat").innerHTML = RT.fmt.empty("Gagal memuat: " + e.message);
  }
}

load();

