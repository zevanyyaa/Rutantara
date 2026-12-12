# Rutantara V4 — Resilient GeoHazard Observatory

## Instalasi (Windows / PowerShell)

Ekstrak ZIP ke folder baru. Database pengguna yang sudah ada tidak ikut dipindahkan; salin database dan data geo asli bila diperlukan. ZIP configured berisi `backend/.env` dengan App ID, Secret Key dan bearer yang diberikan pemilik proyek. Jangan publikasikan ZIP atau `.env`.

```powershell
cd rutantara
python -m pip install -r backend/requirements/base.txt
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Buka `http://127.0.0.1:8000/app/public/index.html` dan `http://127.0.0.1:8000/docs`. Routing V2 dipertahankan; lihat `docs/ROUTING_LOCAL.md`.

## Sumber dan kontrak

- BMKG: `https://data.bmkg.go.id/gempabumi/` (terbaru, M5+, dirasakan). Dokumentasi https://data.bmkg.go.id/gempabumi/ ; cantumkan atribusi BMKG, limit 60 request/menit/IP.
- USGS: FDSN event `https://earthquake.usgs.gov/fdsnws/event/1/query` ; dokumentasi https://earthquake.usgs.gov/fdsnws/event/1/ ; detail https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson_detail.php . Produk PAGER, ShakeMap, DYFI, moment tensor, focal mechanism dan finite fault ditampilkan jika tersedia. Tautan menuju halaman event resmi.
- EMSC: FDSN event `https://www.seismicportal.eu/fdsnws/event/1/query` ; https://www.seismicportal.eu/fdsn-wsevent.html . Format text FDSN, CC BY 4.0; atribusi EMSC. Katalog publik regional 7 hari, M>=2.5, maksimum 1000 event, tidak mewakili katalog lengkap Indonesia.
- EarthScope (sebelumnya IRIS): https://service.earthscope.org/fdsnws/station/1/query ; https://service.earthscope.org/fdsnws/station/docs/1/ . Metadata station-level di bbox Indonesia dengan pembatas waktu saat query, bukan verifikasi sensor hidup atau data gelombang. Atribusi EarthScope dan operator jaringan.
- MAGMA: CAP feed dan detail VEN/VONA dari dokumentasi pemilik proyek. Endpoint JSON autentikasi, laporan gempa, gerakan tanah, seismogram, volcano, summary, WMS, serta lookup tetap membutuhkan mapping resmi. Tidak ada URL atau data fiktif. Salin `backend/config/magma.example.json` ke `backend/config/magma.json`, isi mapping dari koleksi Postman resmi dan `public_display: true` **hanya** jika data memang disetujui untuk ditampilkan publik. Lihat panduan V3. `MAGMA_BEARER_TOKEN` langsung diprioritaskan di atas login. Jika token berubah, edit `.env`, restart backend. Klaim JWT dibaca tanpa verifikasi tanda tangan sebagai petunjuk kedaluwarsa; server MAGMA tetap otoritatif. Klaim `expired_at` berbeda dari `exp` dan timezone issuer tidak diketahui. Tidak ada login otomatis bila mapping login belum tersedia.

## Cache

RAM LRU 256 entri, per-key singleflight, maksimum 64 lock aktif, IO terbatas 8 permintaan bersamaan, timeout dan backoff 45-900 detik. SQLite cache terpisah dari DB utama: `backend/data/cache/geohazard_v4.sqlite3`. Hanya data ter-normalisasi yang dinyatakan publik; tidak ada token, respons login, GPS atau respons lookup. Cache dipisah menurut mapping MAGMA + identitas app (rotasi bearer tidak menghapus snapshot). Nonaktifkan mapping publik/restart dan cache mapping lama tidak akan disajikan kembali. Hapus file cache jika ingin menghapus semua data lokal; hentikan server dahulu. Kuota 32 MiB **payload JSON**, bukan ukuran fisik file SQLite, maksimum 512 snapshot, umur penyimpanan 7 hari. Setelan:

```env
GEOHAZARD_CACHE_ENABLED=true
GEOHAZARD_CACHE_MAX_MB=32
GEOHAZARD_PREWARM_ENABLED=true
GEOHAZARD_PREWARM_SECONDS=120
```

| Feed | TTL | Maksimum umur untuk fallback |
|---|---|---|
| BMKG | 60 s | 6 jam |
| USGS / EMSC | 120 s | 6 jam |
| EarthScope station | 6 jam | 7 hari |
| MAGMA CAP feed | 30 s | 6 jam |
| CAP detail | 30 s (latest) / 6 jam (immutable) | 6 jam |
| MAGMA seismogram/status/summary | 120 s | 6 jam |
| MAGMA laporan gempa/gerakan tanah | 120 s | 3 hari |
| USGS detail | 10 menit | 24 jam |

Snapshot valid dalam TTL tidak melakukan request upstream. Saat refresh gagal, last-known-good dapat disajikan dengan state `stale`, usia snapshot dan `upstream_state`. Kegagalan 401/403 hanya boleh fallback ke data yang sebelumnya disetujui untuk publik dengan mapping yang sama. Data kedaluwarsa melewati batas tidak dikirim. `ok` berarti data dalam TTL, bukan heartbeat jaringan. Cache prewarm beroperasi **ketika server berjalan**; untuk deployment multi-worker nonaktifkan prewarm pada worker tambahan dan gunakan rate limiting/koordinator terpusat. Cache singleflight dan counter per proses, bukan distributed lock.

Browser menyimpan snapshot dashboard publik maksimal 1.5 juta karakter dalam localStorage. Saat gateway offline dan aset halaman tersedia, browser memuat snapshot dengan label kedaluwarsa, batas usia per sumber; tidak menyimpan token, koordinat pin/GPS, WMS config atau lookup. Media dan tile tidak dijamin tersedia offline. Tidak mengisi cache jika belum pernah sukses mengambil data. Tidak membuat peringatan aktif dari snapshot lama. Browser cache bisa dihapus dengan menghapus data situs (`rt_public_geohazard_v4`).

## Observatorium

- Filter EMSC pada peta utama; stasiun publik layer terpisah, pencarian kode/nama, fokus koordinat.
- Kandidat pasangan USGS vs EMSC: selisih waktu <=45 detik, epicenter <=60 km, magnitudo <=0.6; harus mutually unique. Tidak menggabungkan pasangan ambigu, tidak menjumlahkan jumlah gempa lintas katalog. Menampilkan selisih kedalaman/magnitudo/koordinat/waktu. Toleransi heuristik bukan asosiasi seismologis resmi, skala magnitudo dapat berbeda.
- Panel ketahanan cache, hit RAM/disk, fallback, usia data dan klaim autentikasi. Detail event USGS memuat inventaris produk jika tersedia. Tidak memprediksi gempa.

## Endpoint tambahan

- `GET /api/v1/geohazard/cache/status`
- `GET /api/v1/geohazard/compare`
- `GET /api/v1/geohazard/stations`
- `GET /api/v1/geohazard/usgs/detail/{event_id}`
- Dashboard V3 kini berisi feed `emsc`, `stations`, metadata cache dan status autentikasi.

## Pengujian dan batasan

```powershell
cd backend
python -m unittest discover -s tests/geohazard -v
python -m pytest --noconftest -q tests/unit/test_routing_local.py
```

Fixture test hanya sintetis. Lingkungan pembuatan paket tidak dapat me-resolve host API eksternal, sehingga autentikasi dan kontrak respons produksi belum diverifikasi. Startup penuh terhalang dependensi `python-jose` dan `aiosqlite` yang tidak terpasang di lingkungan uji (keduanya tercantum di requirements). Uji Chromium terhalang kebijakan navigasi lingkungan; sintaks JS dan keberadaan elemen HTML diverifikasi, bukan validasi visual atau end-to-end browser. Tidak ada data cache produksi disertakan. Instal dependensi lengkap dan uji pada jaringan tujuan sebelum digunakan. Rutantara bukan sistem peringatan resmi, dan metadata/katalog tidak menjamin keselamatan.
