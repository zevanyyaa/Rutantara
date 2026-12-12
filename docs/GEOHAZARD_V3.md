# Rutantara V3 — GeoHazard Observatory

## Status implementasi dan sumber

- **BMKG**: `https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json`, `gempaterkini.json`, `gempadirasakan.json` serta gambar `https://static.bmkg.go.id/<kode>.jpg`. Referensi: https://data.bmkg.go.id/gempabumi/. Tiga daftar BMKG tidak dijumlahkan sebagai kejadian nasional; deduplikasi untuk visualisasi dilakukan berdasarkan timestamp + koordinat. Revisi koordinat/waktu dapat menghasilkan entri terpisah.
- **USGS**: `https://earthquake.usgs.gov/fdsnws/event/1/query` (GeoJSON, 7 hari bergulir, M≥2.5, minlatitude=-11.5, maxlatitude=6.5, minlongitude=94.5, maxlongitude=141.5, limit=1000). Referensi: https://earthquake.usgs.gov/fdsnws/event/1/ dan https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php. Kotak koordinat mencakup perairan sekitar serta bagian negara tetangga; bukan batas kedaulatan. Grafik hanya deskriptif, bukan waveform, MMI lokal, atau prediksi gempa. Hari UTC pertama/terakhir parsial.
- **PVMBG/MAGMA CAP**: sesuai dokumentasi yang diberikan, `https://vsi.esdm.go.id/data/api/public/cap/feed` (Atom), `/data/api/public/cap/ven/{uuid}` (CAP XML), `/data/api/public/cap/vona/latest/{smithsonianId}` (CAP XML). Detail dari tautan feed diproses hanya jika path berada pada host/path CAP yang diizinkan. VONA per notice diizinkan jika format tautan cocok; struktur path itu belum diuji langsung. CAP ini untuk aktivitas vulkanik, bukan feed peringatan gempa/tsunami. Area circle/polygon CAP adalah area notifikasi sesuai dokumen, bukan rekomendasi zona aman. Masa berlaku diperiksa saat membaca, bukan disimpulkan dari status warna.
- **PVMBG JSON, seismogram, WMS, point-in-polygon**: gateway dan UI tersedia; endpoint persis dan kontrak respons belum tersedia dalam cuplikan dokumen yang diberikan. Jangan menebak. Bagian ini tampil *Belum dikonfigurasi* sampai operator memasukkan mapping valid dari koleksi MAGMA. Untuk gambaran fitur resmi: https://geologi.esdm.go.id/pvmbg dan https://magma.esdm.go.id.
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
```

`MAGMA_CONFIG_PATH` relatif terhadap `backend/` atau absolute path. Salin `backend/config/magma.example.json` menjadi `backend/config/magma.json`. Jika sudah memperoleh **access token** dari Authentication > Login yang didokumentasikan, isi `MAGMA_BEARER_TOKEN` sementara (akan digunakan langsung; tangani expiry dengan mengganti token). Jika ingin login otomatis, kosongkan Bearer dan isi `login` pada config sesuai request Login yang sebenarnya:

- `path`: path relatif `/data/api/...` pada host tetap `vsi.esdm.go.id`; tanpa query string. Salin dari Postman.
- `encoding`: `json` atau `form`; hanya POST didukung.
- `body`: nama field yang benar dari request. Isi *nilai* field ID dengan literal `$APP_ID`, field secret dengan `$SECRET_KEY`, bukan nilai asli. Field tambahan statis hanya jika benar-benar diperlukan oleh dokumentasi.
- `token_path`: jalur dot notation menuju access token dalam respons, misalnya `data.token` **jika** itu memang nama field sebenarnya.
- `expires_in_path`: jalur menuju TTL detik, opsional; default 300 detik, maksimal cache 1800 detik. Pada 401/403 gateway mencoba login ulang satu kali jika menggunakan login otomatis. Bearer manual tidak direfresh otomatis.

`tools/magma_inventory.py` membantu mengekstrak nama request, metode, path dan field path dari export koleksi Postman resmi secara offline. Jangan bagikan file environment yang berisi secret. Inventaris bukan penemuan endpoint live dan tidak otomatis menentukan field.

```powershell
python tools/magma_inventory.py "MAGMA - OPEN API v2 (Public).postman_collection.json" --out magma_inventory.json
```

Pilih request untuk `earthquake` (analisis geologi gempa/tsunami), `landslide` (kejadian dan tanggapan), `seismic` (helicorder/seismogram), `volcano` (status/VAR), `summary` (ringkasan). Masing-masing endpoint adalah satu GET JSON; isi:

- `path` URL relatif yang terverifikasi; `params` objek parameter tetap yang sesuai dokumentasi (mis. ukuran halaman bila didukung; tidak ada pagination upstream otomatis).
- `items_path`: jalur menuju array laporan dari response example, `""` bila array root. Jika objek tunggal, set `single: true` dan arahkan `items_path` ke objek itu.
- `fields`: key tujuan -> jalur dot menuju nilai sumber. Key `title` wajib. Field opsional: `id`, `time` (ISO 8601 dengan offset), `lat`, `lon`, `magnitude`, `depth_km`, `description`, `instruction`, `status`, `url`, `tsunami`, `felt`, `mmi`, `mechanism`, `impact`, `cause`, `location`, `station`, `image_url`, `period`, `unit`, `value`. Koordinat harus berupa field lat/lon terpisah, kedalaman km, bukan meter. Data dengan waktu/koordinat yang tidak bisa dinormalisasi tidak akan dipakai pada filter waktu/peta. Jika format sumber membutuhkan konversi khusus, tambahkan adapter normalisasi berdasarkan kontrak yang nyata. Teks dibatasi 4.000 karakter untuk publikasi; detail resmi tetap rujukan utama.
- `public_display: true` hanya setelah memastikan syarat akses memperbolehkan publikasi field tersebut. Gateway tidak mem-publish payload mentah, header auth atau field internal lainnya. Hasil dibatasi 500 entri per domain. Tombol filter tanggal/laporan bekerja terhadap sampel yang telah dimuat, bukan query seluruh katalog MAGMA.

### WMS dan lookup

`wms.path`: salin endpoint passthrough WMS resmi tanpa query. `wms.layers`: isi array objek `id` (slug lokal), `name` (nama layer resmi dari GetCapabilities), `label` (nama tampilan). Gateway meminta GetMap WMS 1.1.1, EPSG:3857, 256x256, PNG transparan dengan bbox tile yang dihitung backend. Jika server hanya mendukung CRS/versi lain, sesuaikan adapter setelah verifikasi dokumentasi. Tidak mengizinkan URL/layer sewenang-wenang dari browser. Lookup tidak memakai token menurut cuplikan dokumen: isi `lookup.path`, `lookup.params` sebagai mapping `{ "lat": "<nama parameter latitude>", "lon": "<nama parameter longitude>" }`, `lookup.items_path`, `lookup.fields` dan `public_display`. Adapter default GET JSON; respons lain harus dipetakan sesuai kontrak. Browser meminta konfirmasi sebelum koordinat dikirim; backend tidak cache hasil lookup. Seismogram ditampilkan jika feed publik yang terpetakan menyediakan `image_url` PNG/JPEG dari domain resmi MAGMA. Tidak meneruskan Bearer ke endpoint media; media privat tetap tidak ditampilkan.

Restart API sesudah mengubah `.env` atau `magma.json`. Cek panel **Kesehatan & cakupan sumber** atau `GET /api/v1/geohazard/dashboard`. Status: `ok`, `stale`, `unavailable`, `not_configured`, `auth_required`, `invalid_response`. Error tidak diubah menjadi daftar kosong palsu. Server tidak menyimpan kredensial di response. `fetched_at` adalah saat fetch terakhir sukses, bukan waktu kejadian.

## Endpoint internal baru

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/api/v1/geohazard/dashboard` | Sepuluh feed independen + status + daftar layer |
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
        -> MAGMA mapped JSON, bearer server-only
        -> MAGMA WMS / lookup, public media proxy
  -> API arsip, akun, keluarga, routing V2 (tetap)
```

Cache per proses: BMKG 60 s, USGS/JSON MAGMA 120 s, CAP feed/latest 30 s, CAP immutable 6 jam. Retry backoff 45 s; stale maksimal 6 jam untuk feed error biasa, tanpa fallback bila kredensial/konfigurasi tidak diizinkan. Pembaruan browser setiap 60 s saat halaman terlihat. Cache belum didistribusikan antar worker; untuk deployment ramai gunakan shared cache dan edge rate limiter (sesuaikan per-IP behind reverse proxy dan batas API provider). Tidak ada retry loop tak terbatas. Upstream host fixed, redirect tidak diikuti, batas respons, XML DTD/entities dilarang. Laporan data, peta bahaya, dan peringatan resmi tetap perlu diverifikasi. Data baru tidak mengubah kalkulasi evakuasi secara otomatis. Peta dasar perlu internet ke OpenStreetMap.

## Verifikasi yang dilakukan

```powershell
cd backend
python -m unittest discover -s tests/geohazard -v
```

Unit test normalisasi, respons upstream simulasi (MockTransport), cache, autentikasi, CAP expiry, lookup, WMS, media, validasi URL, timestamp, dan CSV. Browser QA Chromium offline dengan file HTML/CSS/JS yang sama dan fixture sintetis: filter, dialog detail CAP, lokasi simulasi, lookup, grafik, arsip, unduh CSV, checklist, dark mode, viewport 390px. Uji HTTP router terisolasi juga menggunakan fixture. **Tidak** diuji dengan server MAGMA, BMKG, USGS, database penuh, OSRM langsung atau sistem produksi; DNS eksternal tidak tersedia dan lingkungan tidak memiliki seluruh dependensi aplikasi lama (`structlog`, Redis driver, dan lainnya). Kebijakan Chromium lingkungan ini memblokir navigasi ke server lokal, jadi QA browser dilakukan dengan DOM inline + mock fetch, tidak menyatakan end-to-end live. Semua fixture diberi label UJI dan tidak digunakan oleh aplikasi produksi.
