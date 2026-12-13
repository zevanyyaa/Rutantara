# Rutantara

**Kenali bumi. Siapkan langkah.**

Rutantara adalah platform informasi geobencana untuk wilayah Indonesia: gempa bumi
terkini dan arsip historis, laporan gunung api dan gerakan tanah dari MAGMA, cek zona
bahaya, rute evakuasi, pencarian ruang terbuka aman, peringatan untuk wilayah sendiri
dan anggota keluarga, serta ruang kerja petugas. Seluruh antarmuka berbahasa Indonesia.

> **Rutantara bukan sistem peringatan resmi.** Rujukan resmi gempa dan tsunami adalah
> **BMKG** (bmkg.go.id) dan **BNPB**. Selalu ikuti arahan petugas dan otoritas setempat.

---

## Daftar isi

1. [Fitur](#fitur)
2. [Teknologi](#teknologi)
3. [Prasyarat](#prasyarat)
4. [Instalasi lokal](#instalasi-lokal)
5. [Konfigurasi](#konfigurasi)
6. [Data MAGMA (opsional)](#data-magma-opsional)
7. [Menjalankan di server produksi](#menjalankan-di-server-produksi)
8. [Perintah CLI](#perintah-cli)
9. [Pengujian](#pengujian)
10. [Struktur folder](#struktur-folder)
11. [Dokumentasi lanjutan](#dokumentasi-lanjutan)
12. [Kredit dan lisensi](#kredit-dan-lisensi)

---

## Fitur

**Publik (tanpa login)**
- Peta dan daftar gempa terbaru dari BMKG dan USGS, dengan filter, legenda, ShakeMap
  dan perbandingan katalog.
- Observatorium geobencana: laporan gunung api (VAR), gempa dan gerakan tanah dari
  MAGMA/PVMBG, CAP, seismogram, serta arsip yang bisa dicari.
- Cek zona bahaya untuk sebuah titik (meminta persetujuan sebelum koordinat dikirim).
- Simulasi evakuasi di halaman depan.

**Warga (login)**
- Status bencana terdekat dari lokasi pengguna dan peringatan layar penuh saat
  wilayahnya atau anggota keluarganya berada di area terdampak.
- Rute ke titik evakuasi terdaftar (OSRM bila tersedia) dan pencarian **ruang terbuka
  aman** dari OpenStreetMap: menjauh dari gedung bertingkat (aturan 1,5 kali tinggi
  bangunan), lengkap dengan rute jalan kaki.
- Keluarga: kode undangan, berbagi lokasi saat bencana (dengan persetujuan), check-in.
- Panduan darurat, laporan warga, informasi pesisir dan tsunami, riwayat.

**Petugas dan admin**
- Antrean verifikasi laporan, bencana aktif, peta live, peringatan, arsip, analitik,
  status sumber data, simulasi bencana, pengguna, zona dan titik aman.

**Sistem**
- Ingesti realtime (BMKG, USGS) dan arsip historis (ISC, USGS) dengan filter wilayah
  Indonesia dan deduplikasi lintas sumber.
- Klasifikasi level bencana (biasa, waspada, besar, darurat) dan potensi tsunami.
  Gempa hanya digabung ke bencana aktif yang radiusnya mencakup gempa itu, dan gempa
  susulan yang lebih kecil tidak menurunkan level.
- PWA dengan cache offline, tema terang dan gelap, CSP ketat (tanpa skrip inline).

---

## Teknologi

| Bagian | Teknologi |
|---|---|
| Backend | Python 3.11+, FastAPI, Uvicorn, SQLAlchemy (async), Alembic |
| Basis data | SQLite (dev dan server tunggal) atau PostgreSQL + PostGIS |
| Geospasial | Shapely, pyproj, rasterio, networkx (graf jalan kaki), OSM Overpass, OSRM |
| Antrean dan realtime | Redis (opsional untuk satu proses), ARQ, APScheduler, WebSocket, SSE |
| Frontend | HTML, JavaScript tanpa framework, Leaflet, Tailwind CSS 3.4 |

---

## Prasyarat

Wajib:
- **Python 3.11 atau lebih baru**
- **Node.js 18 atau lebih baru** (hanya untuk build CSS Tailwind)
- **Git**

Opsional:
- **Redis 7**: dibutuhkan bila API dijalankan lebih dari satu proses. Untuk satu proses,
  aplikasi tetap berjalan tanpa Redis.
- **OSRM**: rute jalan sungguhan ke titik evakuasi. Tanpa OSRM, aplikasi memakai rute
  cadangan. Pencarian ruang terbuka tidak butuh OSRM.
- **PostgreSQL 16 + PostGIS 3.4**: untuk skala besar. SQLite cukup untuk satu server.

---

## Instalasi lokal

Langkah berikut sudah diuji dari salinan bersih repositori (Linux, Python 3.12).

### 1. Ambil kode

```bash
git clone https://github.com/zevanyyaa/Rutantara.git
cd Rutantara
```

### 2. Buat virtualenv dan pasang dependensi

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e "backend[dev]"
```

Pemasangan pertama bisa memakan waktu beberapa menit karena paket geospasial
(rasterio, scipy, pandas) berukuran besar.

### 3. Siapkan file `.env`

```bash
cp .env.example backend/.env
```

Lalu buka `backend/.env` dan isi minimal:

```bash
# Kunci rahasia JWT. Buat dengan:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"
SECRET_KEY=isi-dengan-string-acak-panjang
```

Nilai lain sudah punya default untuk pengembangan (SQLite di `backend/rutantara.db`).
Aplikasi juga membaca `.env` di root repo bila ada. Lihat [Konfigurasi](#konfigurasi).

### 4. Build CSS

File `frontend/shared/css/app.build.css` tidak disimpan di git, jadi harus dibuat:

```bash
npx -y tailwindcss@3.4.19 -i frontend/shared/css/app.css \
  -o frontend/shared/css/app.build.css --minify
```

Ulangi perintah ini setiap kali `frontend/shared/css/app.css` diubah.

### 5. Isi data awal dan buat akun admin

```bash
cd backend
python -m app.cli seed                                    # opsional: data dan akun demo
python -m app.cli create_admin --email admin@contoh.id --nama "Administrator"
```

`create_admin` meminta password lewat prompt. Admin tidak bisa mendaftar sendiri dari
web; akun admin hanya dibuat lewat perintah ini. Menjalankannya lagi untuk email yang
sama akan mengatur ulang password-nya.

Akun demo dari `seed` (hanya untuk lokal, jangan dipakai di server publik):

| Peran | Email | Password |
|---|---|---|
| Warga | `warga@demo.rutantara.id` | `Demo12345` |
| Petugas | `petugas@demo.rutantara.id` | `Demo12345` |

Tabel database dibuat otomatis saat aplikasi pertama kali jalan. Untuk PostgreSQL,
jalankan `alembic upgrade head` dari folder `backend`.

### 6. Jalankan

```bash
# masih di folder backend
uvicorn app.main:app --reload --port 8000
```

Di terminal kedua, jalankan scheduler. Proses ini mengambil gempa BMKG dan USGS secara
berkala, mengevaluasi level bencana, dan mengirim peringatan. Tanpa scheduler, data gempa
dan status bencana tidak diperbarui otomatis.

```bash
cd backend && source ../.venv/bin/activate
python -m app.scheduler
```

Buka:
- `http://localhost:8000`: halaman depan
- `http://localhost:8000/app/public/login.html`: masuk (warga ke `/app/user/`,
  admin dan petugas ke `/app/admin/`)
- `http://localhost:8000/docs`: dokumentasi API interaktif (Swagger)
- `http://localhost:8000/api/v1/health`: cek kesehatan

---

## Konfigurasi

Semua setelan ada di `.env.example` beserta komentarnya. Yang paling sering diubah:

| Variabel | Fungsi |
|---|---|
| `APP_ENV` | `dev`, `prod` atau `test` |
| `SECRET_KEY` | Kunci JWT. Wajib diganti, minimal 32 karakter acak |
| `DB_URL` | Default `sqlite+aiosqlite:///./rutantara.db`; PostgreSQL: `postgresql+asyncpg://...` |
| `REDIS_URL` | Alamat Redis (opsional untuk satu proses) |
| `TRUSTED_HOSTS`, `CORS_ORIGINS` | Domain yang diizinkan. Tambahkan domain produksi Anda |
| `PUBLIC_BASE_URL` | URL publik, dipakai untuk tautan di email |
| `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email verifikasi dan reset password. Tanpa SMTP, login tetap jalan, tetapi reset password lewat email ditolak dengan pesan yang jelas |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` | Web Push |
| `BMKG_ENABLED`, `USGS_ENABLED`, `ISC_ENABLED` | Sumber data gempa |
| `OSRM_URL`, `OSRM_ENABLED` | Server OSRM untuk rute jalan |
| `OPEN_AREA_*` | Pencarian ruang terbuka: radius, ambang gedung tinggi, faktor jarak aman, endpoint Overpass, cache |
| `MAGMA_*` | Kredensial dan sinkronisasi MAGMA (lihat bagian berikut) |

Membuat kunci VAPID:

```bash
python -c "from py_vapid import Vapid; v=Vapid(); v.generate_keys(); print(v.private_pem())"
```

> Jangan pernah meng-commit `.env`. File itu sudah ada di `.gitignore`.

---

## Data MAGMA (opsional)

Laporan gunung api, gempa dan gerakan tanah dari MAGMA (Badan Geologi) membutuhkan
kredensial API milik Anda sendiri:

```bash
MAGMA_APP_ID=...
MAGMA_SECRET_KEY=...
MAGMA_SYNC_ENABLED=true
```

Saat aktif, worker di dalam aplikasi menyalin data MAGMA ke arsip lokal
`backend/data/magma.sqlite3` secara bertahap (sekitar satu halaman per menit). Arsip
ini tetap bisa dipakai walau kredensial kelak dicabut, jadi sebaiknya ikut di-backup.

Untuk mengunduh seluruh riwayat laporan gunung api (VAR) lebih cepat, jalankan sekali:

```bash
cd backend
python -m app.cli.magma_var_backfill --rate 1     # 1 halaman per detik; bisa dihentikan dan dilanjutkan
```

Detail endpoint dan batasannya: [docs/GEOHAZARD_V4.md](docs/GEOHAZARD_V4.md).

---

## Menjalankan di server produksi

Contoh berikut untuk satu server Linux dengan SQLite, Node.js dan
[PM2](https://pm2.keymetrics.io/) sebagai pengelola proses. Systemd juga bisa dipakai
dengan perintah yang sama.

### 1. Pasang dan siapkan

Ikuti langkah 1 sampai 5 di [Instalasi lokal](#instalasi-lokal), lalu di `backend/.env`:

```bash
APP_ENV=prod
SECRET_KEY=...                       # baru, acak, jangan pakai contoh
TRUSTED_HOSTS=domain-anda.id,localhost,127.0.0.1
CORS_ORIGINS=https://domain-anda.id
PUBLIC_BASE_URL=https://domain-anda.id
```

Jangan menjalankan `seed` di server publik: akun demonya memakai password yang tercantum
di README ini.

### 2. Jalankan API dengan PM2

```bash
cd backend
pm2 start ../.venv/bin/python --name rutantara -- \
  -m uvicorn app.main:app --host 127.0.0.1 --port 8000 \
  --proxy-headers --forwarded-allow-ips 127.0.0.1
pm2 save
pm2 startup        # ikuti perintah yang dicetak agar PM2 jalan lagi setelah reboot
```

`--forwarded-allow-ips` diisi alamat reverse proxy Anda, agar alamat IP pengguna terbaca
benar untuk pembatasan laju (rate limit).

Jalankan juga scheduler (polling gempa, evaluasi bencana, peringatan, pembersihan data):

```bash
pm2 start ../.venv/bin/python --name rutantara-scheduler -- -m app.scheduler
pm2 save
```

Jalankan scheduler hanya **satu** salinan, agar gempa tidak diproses dua kali.

### 3. Reverse proxy dan HTTPS

Letakkan Nginx, Caddy atau Cloudflare Tunnel di depan port 8000. Teruskan header
`Host`, `X-Forwarded-For` dan `X-Forwarded-Proto`, serta izinkan upgrade WebSocket
untuk path `/ws/`. Contoh konfigurasi Nginx ada di [`infra/nginx/`](infra/nginx/).

### 4. Pembaruan kode

```bash
git pull
source .venv/bin/activate && pip install -e "backend[dev]"
npx -y tailwindcss@3.4.19 -i frontend/shared/css/app.css -o frontend/shared/css/app.build.css --minify
pm2 restart rutantara rutantara-scheduler
```

File frontend dilayani langsung dari folder `frontend/`, jadi perubahan HTML, JS dan
gambar langsung aktif. Perubahan kode Python baru aktif setelah restart.

### 5. Tugas terjadwal (disarankan)

```cron
# Backup harian kedua database ke server lain (lihat skrip untuk variabel tujuannya)
30 2 * * * /path/ke/Rutantara/tools/backup-db.sh >> /path/ke/Rutantara/backend/data/backup-db.log 2>&1
# Isi cache peta OSM kota rawan gempa tiap Minggu, agar pencarian ruang terbuka
# tetap jalan saat server Overpass publik penuh
30 3 * * 0 cd /path/ke/Rutantara/backend && ../.venv/bin/python -m app.cli.open_area_prewarm >> data/open-area-prewarm.log 2>&1
```

`tools/backup-db.sh` memakai backup online SQLite (aman saat aplikasi menulis), memeriksa
integritas salinannya, lalu mengirimnya lewat SSH ke `BACKUP_HOST:BACKUP_DIR` dan
menyimpan 14 hari terakhir. Isi `BACKUP_HOST` dengan alias SSH server backup Anda.

### Alternatif: Docker Compose

Konfigurasi Docker (PostGIS, Redis, API, worker, scheduler, realtime, Nginx) tersedia di
[`infra/compose/`](infra/compose/):

```bash
cp .env.example .env
docker compose -f infra/compose/docker-compose.yml up -d --build
docker compose -f infra/compose/docker-compose.yml exec api alembic upgrade head
docker compose -f infra/compose/docker-compose.yml exec api python -m app.cli create_admin --email admin@contoh.id
```

Konfigurasi Docker belum diuji ulang untuk rilis ini. Cara yang sudah teruji adalah
virtualenv + PM2 di atas.

---

## Perintah CLI

Jalankan dari folder `backend` dengan virtualenv aktif.

| Perintah | Fungsi |
|---|---|
| `python -m app.cli create_admin --email E [--nama N]` | Buat admin atau atur ulang password-nya |
| `python -m app.cli seed` | Data dan akun demo (lokal saja) |
| `python -m app.cli backfill --start 2000-01-01 --sumber USGS` | Isi arsip gempa historis (`--resume` untuk melanjutkan) |
| `python -m app.cli import_csv --file data.csv --sumber USGS` | Impor katalog gempa dari CSV FDSN |
| `python -m app.cli simulate --skenario gempa_m7` | Simulasi bencana (`gempa_m7`, `tsunami`, `gempa_kecil`, atau `--magnitudo --lat --lon`) |
| `python -m app.cli purge --expired` | Hapus lokasi live yang sudah lewat masa simpan (`--retensi`, `--semua`) |
| `python -m app.cli.magma_var_backfill --rate 1` | Unduh seluruh riwayat VAR MAGMA |
| `python -m app.cli.open_area_prewarm` | Isi cache OSM ruang terbuka untuk kota rawan |

Proses jangka panjang:

| Proses | Kapan dibutuhkan |
|---|---|
| `uvicorn app.main:app` | Selalu. Juga menjalankan sinkronisasi MAGMA dan pemanasan feed publik |
| `python -m app.scheduler` | Selalu, satu salinan. Polling gempa, evaluasi bencana, peringatan |
| `python -m app.worker`, `python -m app.realtime` | Hanya untuk skala besar dengan Redis |

Target `make` tersedia untuk sebagian perintah di atas; lihat `make help`.

---

## Pengujian

```bash
cd backend
python -m pytest -q                 # semua tes (unit, integrasi, e2e, geohazard)
python -m pytest tests/unit -q      # hanya unit
ruff check app tests                # linter
```

Tes memakai database sementara, jadi data lokal Anda tidak tersentuh. Uji beban opsional
ada di `tests/load/`.

---

## Struktur folder

```
Rutantara/
├── backend/
│   ├── app/
│   │   ├── api/          # endpoint REST v1 dan WebSocket
│   │   ├── cli/          # perintah admin dan pemeliharaan
│   │   ├── config/       # settings (.env) dan konstanta
│   │   ├── domain/       # logika inti: bencana, routing, ruang terbuka, geohazard/MAGMA
│   │   ├── ingestion/    # fetcher, parser, filter Indonesia, deduplikasi
│   │   ├── models/       # model SQLAlchemy
│   │   ├── repositories/ # akses data
│   │   ├── services/     # alur bisnis (auth, bencana, keluarga, status warga)
│   │   └── main.py       # aplikasi FastAPI
│   ├── data/             # geojson Indonesia (di git); arsip MAGMA dan cache OSM (tidak)
│   └── tests/
├── frontend/
│   ├── public/           # halaman depan, login, daftar
│   ├── user/             # dashboard warga
│   ├── admin/            # ruang petugas
│   ├── pwa/              # service worker, manifest, ikon
│   └── shared/           # CSS, JS bersama, logo
├── infra/                # docker, compose, nginx, k8s, osrm, monitoring
├── docs/                 # arsitektur, API, operasional, privasi, panduan, ADR
└── tools/                # skrip bantu (backup database, dll.)
```

---

## Dokumentasi lanjutan

- Arsitektur: [`docs/arsitektur/`](docs/arsitektur/)
- API: [`docs/api/`](docs/api/), atau Swagger di `/docs` saat aplikasi berjalan
- Operasional, backup dan pemulihan: [`docs/operasional/`](docs/operasional/)
- Privasi dan retensi data: [`docs/privasi/`](docs/privasi/)
- Panduan warga, petugas dan admin: [`docs/panduan/`](docs/panduan/)
- Keputusan desain (ADR): [`docs/adr/`](docs/adr/)
- Routing lokal dan OSRM: [`docs/ROUTING_LOCAL.md`](docs/ROUTING_LOCAL.md)
- Observatorium geobencana dan MAGMA: [`docs/GEOHAZARD_V4.md`](docs/GEOHAZARD_V4.md)
- Riwayat perubahan: [`CHANGELOG.md`](CHANGELOG.md)

---

## Kredit dan lisensi

Sumber data: **BMKG**, **USGS**, **ISC**, **MAGMA Indonesia / PVMBG (Badan Geologi)**.
Peta dan data bangunan: **OpenStreetMap** contributors.

Lisensi kode: MIT, lihat [LICENSE](LICENSE).

> Rutantara bukan sistem peringatan resmi. Rujukan resmi: **BMKG** (bmkg.go.id) dan
> **BNPB**.
