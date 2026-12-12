# V4.1 - Hotfix laporan PVMBG

Masalah: pesan `Konfigurasi endpoint MAGMA belum diisi` berasal dari gateway JSON MAGMA, bukan dari SQLite, port, maupun keberadaan token. Dokumentasi yang tersedia mencakup CAP Feed, VEN dan VONA. URL serta skema login, analisis gempa, gerakan tanah dan seismogram JSON belum tersedia. Tidak ada endpoint JSON rekaan dalam hotfix ini.

## Sumber publik alternatif

- Indeks resmi: https://geologi.esdm.go.id/pvmbg/arsip-berita
- GET halaman pertama, tanpa App ID, Secret Key atau Bearer Token.
- Hanya tautan artikel dan judul pada rute resmi `analisis-geologi/<UUID>` dan `kejadian-gerakan-tanah/<UUID>` diproses; tidak mengumpulkan isi lengkap artikel. Tanggal dalam judul, jika dapat diparsing, dilabeli sebagai tanggal pada judul, bukan jam kejadian.
- Cache SQLite V4 tetap digunakan, dengan satu permintaan per TTL 30 menit, stale fallback maksimal 7 hari. Cache tidak menampung kredensial atau HTML mentah. Bila belum ada snapshot atau suatu kategori tidak muncul di halaman pertama, tampilkan referensi historis bawaan dengan sumber asli.
- Dashboard memilih MAGMA JSON apabila tersedia dan berisi laporan; jika tidak, gunakan arsip web sebagai alternatif. `magma_earthquake` dan `magma_landslide` tetap melaporkan status API yang sebenarnya; `pvmbg_web_earthquake` dan `pvmbg_web_landslide` mempunyai status sendiri.
- Arsip web tidak memasok koordinat, magnitudo, waktu kejadian, status tsunami atau instruksi evakuasi ke mesin routing. Bukan feed peringatan aktif.

Empat referensi historis bawaan diverifikasi pada 12 Desember 2026 melalui arsip resmi dan halaman laporan (22, 21, 15 dan 25 November 2026). Status `archive` tidak memiliki `fetched_at` dan tidak dihitung sebagai feed live.

## Upgrade dari V4

1. Hentikan Uvicorn lama (Ctrl+C pada CMD server).
2. Ekstrak ZIP patch ke root `rutantara` yang berisi `backend` dan `frontend`, overwrite file yang sama. Jangan menghapus `.env`, database atau cache lama.
3. Dari `backend`, jalankan `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` (atau port yang sebelumnya dipakai jika tersedia).
4. Buka `/app/public/index.html`, Ctrl+F5. Jika masih ada tampilan lama, unregister service worker lama melalui DevTools > Application > Service Workers, lalu reload. Versi aset dan nama cache PWA telah dinaikkan.
5. Periksa `/api/v1/geohazard/dashboard`: status MAGMA dan status indeks Badan Geologi harus terpisah. Tidak perlu install dependency baru atau migrasi DB.

## Batasan dan pengujian

67 tes backend (unittest, mock HTTP) termasuk 12 tes arsip publik baru. Parser menggunakan kontrak tautan yang terlihat pada situs resmi. Akses HTTPS langsung dari lingkungan build gagal DNS, sehingga parser belum divalidasi terhadap HTML live yang diunduh langsung. Jika struktur halaman berubah atau sumber menolak request, sistem menampilkan snapshot / referensi historis dengan penanda yang sesuai. Mapping endpoint JSON MAGMA tetap belum tersedia. Kredensial V4 tidak diubah.
