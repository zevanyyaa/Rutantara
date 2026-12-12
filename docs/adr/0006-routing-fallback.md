# ADR 0006 — Routing lokal fail-closed (menggantikan fallback garis lurus)

Status: diterapkan pada perbaikan routing lokal.

- Kandidat harus aktif, berasal dari data admin/sumber resmi atau impor yang ditinjau, sesuai jenis, dan berada dalam radius lokal. Data demo tidak dipakai secara default.
- Jika batas administrasi lokal disediakan, kandidat dan seluruh geometri harus berada pada poligon yang mencakup lokasi asal.
- OSRM `/table` digunakan untuk mengurutkan, bukan sebagai bukti jalur tersedia. Hanya `/route` dengan geometri valid, snap dekat, dan batas jarak/detour yang lolos dapat ditampilkan.
- Bila `/table` gagal, coba `/route` secara terbatas. Bila tidak ada jalan valid, kembalikan status eksplisit tanpa navigasi.
- Garis lurus tidak pernah menjadi jalur evakuasi. Peta OSM dan zona estimasi tidak memverifikasi kondisi aktual saat bencana.
