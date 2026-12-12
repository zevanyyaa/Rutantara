# Rutantara V3 — GeoHazard Observatory

## Status implementasi dan sumber

- **BMKG**: `https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json`, `gempaterkini.json`, `gempadirasakan.json` serta gambar `https://static.bmkg.go.id/<kode>.jpg`. Referensi: https://data.bmkg.go.id/gempabumi/. Tiga daftar BMKG tidak dijumlahkan sebagai kejadian nasional; deduplikasi untuk visualisasi dilakukan berdasarkan timestamp + koordinat. Revisi koordinat/waktu dapat menghasilkan entri terpisah.
- **USGS**: `https://earthquake.usgs.gov/fdsnws/event/1/query` (GeoJSON, 7 hari bergulir, M≥2.5, minlatitude=-11.5, maxlatitude=6.5, minlongitude=94.5, maxlongitude=141.5, limit=1000). Referensi: https://earthquake.usgs.gov/fdsnws/event/1/ dan https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php. Kotak koordinat mencakup perairan sekitar serta bagian negara tetangga; bukan batas kedaulatan. Grafik hanya deskriptif, bukan waveform, MMI lokal, atau prediksi gempa. Hari UTC pertama/terakhir parsial.
- **PVMBG/MAGMA CAP**: sesuai dokumentasi yang diberikan, `https://vsi.esdm.go.id/data/api/public/cap/feed` (Atom), `/data/api/public/cap/ven/{uuid}` (CAP XML), `/data/api/public/cap/vona/latest/{smithsonianId}` (CAP XML). Detail dari tautan feed diproses hanya jika path berada pada host/path CAP yang diizinkan. VONA per notice diizinkan jika format tautan cocok; struktur path itu belum diuji langsung. CAP ini untuk aktivitas vulkanik, bukan feed peringatan gempa/tsunami. Area circle/polygon CAP adalah area notifikasi sesuai dokumen, bukan rekomendasi zona aman. Masa berlaku diperiksa saat membaca, bukan disimpulkan dari status warna.
- **PVMBG JSON, seismogram, WMS, point-in-polygon**: contoh mapping mengikuti [koleksi MAGMA v2](https://documenter.getpostman.com/view/8106830/2sBY4Mu1rW). Aktifkan per endpoint sesuai izin akun. Feed JSON berautentikasi dibaca dari penyimpanan lokal, sedangkan lookup dan tile diminta saat digunakan.
- **Arsip lokal dan routing V2**: endpoint dan algoritma asli tetap digunakan. Tidak ada migrasi database baru. Data eksternal V3 dipakai sebagai read-only situational awareness; tidak otomatis menjadi catatan bencana aktif, notifikasi darurat, atau poligon larangan OSRM. Titik aman tetap harus diperiksa, dan OSRM lokal tetap diperlukan. Jangan mengandalkan poligon contoh bawaan untuk penilaian keselamatan.

## Instalasi / upgrade dari V2

Ekstrak ZIP patch di root repo `rutantara` (bukan di dalam `backend`). Backup kode/database dan `.env`; patch tidak memuat database atau `.env`. Tambahkan konfigurasi baru di `.env` jika diperlukan; `.env.example` tetap template. Untuk project baru:

```powershell
# Dari root rutantara (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements/base.txt
Copy-Item .env.example .env  # hanya jika belum ada .env
Set-Location backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Untuk proyek lama, aktifkan virtualenv yang sudah ada, jalankan `python -m pip install -r backend/requirements/base.txt`, lalu restart proses API. Jangan mengganti `.env` lama atau database. Buka `http://127.0.0.1:8000/app/public/index.html`. Dokumen OpenAPI: `http://127.0.0.1:8000/docs`. PWA cache key V3 diperbarui; lakukan hard refresh (`Ctrl+F5`) atau hapus cache situs bila tampilan lama muncul. Jika menjalankan Docker, rebuild image frontend/API (CSS build bawaan kini ikut disalin). Periksa README dan `docs/ROUTING_LOCAL.md` untuk worker, scheduler, database, dan OSRM; proses publik V3 menggunakan feed langsung melalui backend sehingga halaman publik dapat berfungsi tanpa worker ingest, tetapi arsip dan fitur privat tetap memakai DB/scheduler yang lama.

## Konfigurasi MAGMA berautentikasi

**Rotasi key yang sudah dibagikan melalui chat.** Tidak ada credential asli pada ZIP. Gunakan `.env` server lokal, jangan masukkan ke HTML/JS, URL, log, atau git. Secret Key dari aplikasi tidak otomatis merupakan Bearer access token Login.

```dotenv
MAGMA_CONFIG_PATH=config/magma.json
MAGMA_APP_ID=<App ID setelah rotasi>
MAGMA_SECRET_KEY=<Secret Key baru>
MAGMA_BEARER_TOKEN=
MAGMA_SYNC_ENABLED=true
```

`MAGMA_CONFIG_PATH` relatif terhadap `backend/` atau absolute path. Salin `backend/config/magma.example.json` menjadi `backend/config/magma.json`. Jika sudah memperoleh **access token** dari Authentication > Login yang didokumentasikan, isi `MAGMA_BEARER_TOKEN` sementara (akan digunakan langsung; tangani expiry dengan mengganti token). Untuk login otomatis sesuai koleksi MAGMA v2, kosongkan Bearer dan gunakan mapping stakeholder pada contoh konfigurasi:

- Login stakeholder memakai `POST /data/api/login/stakeholder` pada `vsi.esdm.go.id` dengan `encoding: "query"`. Backend mengirim `app_id` dan `secret_key` dari environment melalui HTTPS serta mengecualikan URL login dari log HTTP.
- `token_path: "token"` mengambil Bearer dari respons login. Gateway menyimpan token dan jeda login di `backend/data/cache/magma-auth.json` dengan izin akses pemilik. Token digunakan kembali setelah restart sampai tanggal kedaluwarsa dari MAGMA. Gateway mengikuti batas minimal satu jam antarpercobaan login dan memperpanjang jeda bila upstream memberi `Retry-After`.
- Mapping `json` dan `form` tersedia untuk konfigurasi lama. Bearer yang diisi melalui environment tetap diprioritaskan dan diperbarui manual.

`tools/magma_inventory.py` membantu mengekstrak nama request, metode, path dan field path dari export koleksi Postman resmi secara offline. Jangan bagikan file environment yang berisi secret. Inventaris bukan penemuan endpoint live dan tidak otomatis menentukan field.

```powershell
python tools/magma_inventory.py "MAGMA - OPEN API v2 (Public).postman_collection.json" --out magma_inventory.json
```

Pilih request untuk `earthquake` (analisis geologi gempa/tsunami), `landslide` (kejadian dan tanggapan), `seismic` (helicorder/seismogram), `volcano` (status/VAR), `summary` (ringkasan). Masing-masing endpoint adalah satu GET JSON; isi:

- `path` URL relatif yang terverifikasi. `params` mengatur parameter tetap untuk feed snapshot. Impor arsip menggunakan path resmi dan parameter tanggal serta halaman dari kontraknya.
- `items_path`: jalur menuju array laporan dari response example, `""` bila array root. Jika objek tunggal, set `single: true` dan arahkan `items_path` ke objek itu.
- `fields`: key tujuan -> jalur dot menuju nilai sumber. Key `title` wajib. Field opsional: `id`, `time` (ISO 8601 dengan offset), `lat`, `lon`, `magnitude`, `depth_km`, `description`, `instruction`, `status`, `url`, `tsunami`, `felt`, `mmi`, `mechanism`, `impact`, `cause`, `location`, `station`, `image_url`, `period`, `unit`, `value`. Koordinat harus berupa field lat/lon terpisah, kedalaman km, bukan meter. Data dengan waktu/koordinat yang tidak bisa dinormalisasi tidak akan dipakai pada filter waktu/peta. Jika format sumber membutuhkan konversi khusus, tambahkan adapter normalisasi berdasarkan kontrak yang nyata. Teks dibatasi 4.000 karakter untuk publikasi; detail resmi tetap rujukan utama.
- `public_display: true` hanya setelah memastikan syarat akses memperbolehkan publikasi field tersebut. Penyimpanan lokal berisi field yang telah dinormalisasi dan diizinkan. Konfigurasi yang menonaktifkan publikasi langsung menghentikan sinkronisasi dan penyajian feed setelah restart.

### Impor dan pembaruan arsip MAGMA

Worker mengambil arsip kajian gempa dan tanggapan gerakan tanah per halaman sampai selesai. Riwayat VAR diambil per gunung dari daftar laporan VAR terbaru, mulai tanggal paling awal yang diizinkan endpoint (`2015-05-01`). Worker menyimpan posisi halaman dan ID sumber di `backend/data/magma.sqlite3`. Proses yang terhenti melanjutkan halaman terakhir. Laporan yang ID-nya sama diperbarui jika isinya berubah. Simpan direktori `backend/data` pada volume persisten. Worker Uvicorn yang berbagi direktori ini memakai satu kunci berkas untuk mencegah sinkronisasi ganda.

Data dashboard dibaca dari SQLite. Filter tanggal dan pencarian laporan membaca arsip lokal, termasuk histori yang sudah berhasil diimpor. Kajian gempa disegarkan tiap 30 menit dan gerakan tanah tiap 60 menit, dengan overlap tujuh hari karena filter MAGMA memakai tanggal kejadian. VAR terbaru disegarkan tiap 30 menit dan riwayat per gunung diperbarui saat muncul nomor laporan baru. Seismogram menyimpan sampel daftar terbaru tiap 15 menit, ringkasan tiap 60 menit. Ubah `sync_interval_seconds` di mapping feed bila perlu (300–86.400 detik). `MAGMA_SYNC_ENABLED=false` menjeda worker dan tetap mengizinkan pembacaan data yang sudah tersimpan. Gunakan satu volume data bersama per deployment.

Worker memeriksa pekerjaan setiap menit dan membatasi impor ke satu halaman per pekerjaan yang siap. Saat MAGMA menolak akses atau memberi `Retry-After`, posisi impor tersimpan untuk percobaan selanjutnya. Arsip mempertahankan data lama. Dashboard menampilkan usia snapshot dan status sumber secara terpisah dari arsip.

### WMS dan lookup

`wms.path`: salin endpoint passthrough WMS resmi tanpa query. `wms.layers`: isi array objek `id` (slug lokal), `name` (nama layer resmi yang sudah diuji dengan GetMap), `label` (nama tampilan). Contoh memuat layer zonasi Jawa Barat yang didokumentasikan pada koleksi MAGMA. Gateway meminta GetMap WMS 1.1.1, EPSG:3857, 256x256, PNG transparan dengan bbox tile yang dihitung backend. Jika server hanya mendukung CRS/versi lain, sesuaikan adapter setelah verifikasi dokumentasi. Tidak mengizinkan URL/layer sewenang-wenang dari browser. Lookup v2 memakai endpoint publik `my-location` dengan parameter `lat` dan `lng`. Format `location_awareness` menampilkan kategori zona yang tersedia pada respons. Untuk mapping lookup generik: isi `lookup.path`, `lookup.params` sebagai mapping `{ "lat": "<nama parameter latitude>", "lon": "<nama parameter longitude>" }`, `lookup.items_path`, `lookup.fields` dan `public_display`. Adapter default GET JSON; respons lain harus dipetakan sesuai kontrak. Browser meminta konfirmasi sebelum koordinat dikirim; backend tidak cache hasil lookup. Seismogram ditampilkan jika feed publik yang terpetakan menyediakan `image_url` PNG/JPEG dari domain resmi MAGMA. Tidak meneruskan Bearer ke endpoint media; media privat tetap tidak ditampilkan.

Restart API sesudah mengubah `.env` atau `magma.json`. Cek panel **Kesehatan & cakupan sumber** atau `GET /api/v1/geohazard/dashboard`. Status: `ok`, `stale`, `unavailable`, `not_configured`, `auth_required`, `invalid_response`. Error tidak diubah menjadi daftar kosong palsu. Server tidak menyimpan kredensial di response. `fetched_at` adalah saat fetch terakhir sukses, bukan waktu kejadian.

## Endpoint internal baru

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/api/v1/geohazard/dashboard` | Sepuluh feed independen + status + daftar layer |
| GET | `/api/v1/geohazard/magma/archive/{kind}` | Arsip SQLite untuk `earthquake`, `landslide`, dan `volcano`. Filter opsional `start`, `end`, `q`, `limit`, dan `offset` |
| GET | `/api/v1/geohazard/cap/{key}` | Detail CAP (`ven/<UUID>` / `vona/latest/<Smithsonian ID>`) |
| POST | `/api/v1/geohazard/lookup` | Lookup zona berdasarkan `{lat,lon}`, harus dikonfigurasi |
| GET | `/api/v1/geohazard/wms/{layer}/{z}/{x}/{y}.png` | Tile layer WMS terdaftar |
| GET | `/api/v1/geohazard/shakemap/{name}` | Proxy JPEG BMKG dengan basename tervalidasi |
| GET | `/api/v1/geohazard/seismic/media/{media_id}` | Proxy PNG/JPEG seismogram dari feed publik |

## Arsitektur dan pengoperasian

```
Browser (Leaflet + Chart.js + dashboard)
  -> FastAPI /api/v1/geohazard
     -> GeoService / async single-flight cache + rate limit
        -> BMKG, USGS, MAGMA CAP XML
        -> Arsip MAGMA SQLite <- Worker MAGMA v2 (Bearer di server)
        -> MAGMA WMS / lookup, public media proxy
  -> API arsip, akun, keluarga, routing V2 (tetap)
```

Cache feed publik per proses memakai TTL BMKG 60 detik, USGS 120 detik, CAP feed/latest 30 detik dan CAP immutable 6 jam. Browser mengecek backend setiap 60 detik saat halaman terlihat. Cache publik belum didistribusikan antar worker. Untuk deployment ramai, sesuaikan batas per IP dengan proxy dan kuota sumber. Upstream memakai host tetap, tanpa redirect, dengan batas ukuran respons dan parser XML tanpa DTD atau entities. Peta dasar memerlukan OpenStreetMap.

## Verifikasi yang dilakukan

```powershell
cd backend
python -m unittest discover -s tests/geohazard -v
```

Unit test normalisasi, respons upstream simulasi (MockTransport), cache, autentikasi, CAP expiry, lookup, WMS, media, validasi URL, timestamp, dan CSV. Browser QA Chromium offline dengan file HTML/CSS/JS yang sama dan fixture sintetis: filter, dialog detail CAP, lokasi simulasi, lookup, grafik, arsip, unduh CSV, checklist, dark mode, viewport 390px. Uji HTTP router terisolasi juga menggunakan fixture. **Tidak** diuji dengan server MAGMA, BMKG, USGS, database penuh, OSRM langsung atau sistem produksi; DNS eksternal tidak tersedia dan lingkungan tidak memiliki seluruh dependensi aplikasi lama (`structlog`, Redis driver, dan lainnya). Kebijakan Chromium lingkungan ini memblokir navigasi ke server lokal, jadi QA browser dilakukan dengan DOM inline + mock fetch, tidak menyatakan end-to-end live. Semua fixture diberi label UJI dan tidak digunakan oleh aplikasi produksi.
