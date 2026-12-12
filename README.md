# Rutantara V3 — GeoHazard Observatory

**Pembaruan V3:** landing page observatorium geobencana, gateway langsung BMKG/USGS, CAP PVMBG, analitik seismik, ShakeMap, filter lokasi, laporan MAGMA terkonfigurasi, arsip dan checklist. Routing lokal V2 tetap dipertahankan. Mulai dari [panduan V3 dan konfigurasi MAGMA](docs/GEOHAZARD_V3.md). Endpoint MAGMA JSON/WMS/lookup memerlukan kontrak asli; tidak ada credential atau data demo yang disajikan sebagai feed nyata.

---

> **Perbaikan rute lokal:** lihat [panduan routing lokal](docs/ROUTING_LOCAL.md) untuk konfigurasi graf OSRM per mode, titik evakuasi yang ditinjau, batas administrasi, dan pengujian.

# RUTANTARA

Platform monitoring gempa bumi **khusus wilayah Indonesia**: data realtime + arsip
historis (sejak 1900-an), deteksi daerah aman (safe routing), akun pengguna, alert
berlapis, live location saat bencana besar, dan fitur khusus **penduduk pesisir**
dengan deteksi potensi tsunami. Seluruh antarmuka dalam **Bahasa Indonesia**.

> ⚠️ **Rutantara BUKAN sistem peringatan resmi.** Rujukan resmi gempa dan tsunami
> adalah **BMKG** (bmkg.go.id) dan **BNPB**. Selalu ikuti arahan otoritas.

---

## Ringkasan fitur

- **Realtime**: BMKG (prioritas), EMSC WebSocket, USGS feed, FDSN (USGS/EMSC).
- **Arsip historis**: ISC (reviewed), USGS, EMSC — backfill dengan resume.
- **Filter Indonesia**: poligon daratan + ZEE (shapely prepared geometry) + filter teks.
- **Deduplikasi lintas sumber** dengan prioritas & jejak asal.
- **Klasifikasi level**: biasa / waspada / besar / darurat + potensi tsunami.
- **Safe routing** (rute jalan tervalidasi melalui OSRM): saat gempa ke area terbuka dan memilih alternatif rute dengan paparan gedung besar terendah (OSM Overpass); saat tsunami ke shelter/tanah tinggi.
- **Alert berlapis**: Web Push → email → SMS/WA/Telegram (stub), dedupe & throttle.
- **Live location** saat BESAR/DARURAT (konsen + TTL + audit + retensi).
- **Dashboard warga** (mobile-first) & **dashboard admin/petugas** multi-panel.
- **PWA** offline cache, arsip, analitik, simulasi bencana.

---

## Arsitektur singkat

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│  Sumber     │     │  Ingesti     │     │  PostgreSQL   │
│  ISC/USGS/  │────▶│  fetch →     │────▶│  + PostGIS    │
│  EMSC/BMKG  │     │  filter →    │     │  (gempa,      │
└─────────────┘     │  normalize → │     │   bencana,    │
                    │  dedup →     │     │   alert, lokasi)│
                    │  persist     │     └───────┬───────┘
                    └──────┬───────┘             │
                           ▼                     ▼
                    ┌──────────────┐     ┌───────────────┐
                    │  Event bus   │────▶│  Realtime     │
                    │  (SSE/WS)    │     │  gateway      │
                    └──────┬───────┘     └───────┬───────┘
                           ▼                     ▼
                    ┌──────────────┐     ┌───────────────┐
                    │  Domain      │     │  Frontend     │
                    │  disaster/   │     │  (PWA + Leaflet│
                    │  routing/    │     │   + Alpine)   │
                    │  alerting    │     └───────────────┘
                    └──────────────┘
```

Proses terpisah: **api**, **worker**, **scheduler**, **realtime** (agar bisa scale).

Struktur folder lengkap ada di bagian bawah / lihat repo.

---

## Prasyarat

- Python 3.11+
- (Opsional) Node 20+ untuk build CSS Tailwind
- (Opsional) Docker + Docker Compose
- (Produksi) PostgreSQL 16 + PostGIS 3.4, Redis 7, OSRM (self-hosted)

---

## Instalasi (dev, SQLite)

```bash
# 1. Clone & masuk
cd rutantara

# 2. Buat virtualenv & install
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -e "backend[dev]"   # atau: cd backend && pip install -e ".[dev]"

# 3. Konfigurasi
cp .env.example .env            # Windows: copy .env.example .env
# default pakai SQLite: DB_URL=sqlite+aiosqlite:///./rutantara.db

# 4. Siapkan geodata (poligon Indonesia, wilayah, pesisir)
cd backend
python scripts/prepare_geojson.py

# 5. Migrasi & seed
alembic upgrade head            # atau: tabel otomatis dibuat saat dev (SQLite)
python -m app.cli.seed

# 6. Buat admin
python -m app.cli.create_admin --email admin@rutantara.id --nama Administrator

# 7. Jalankan API
uvicorn app.main:app --reload --port 8000
# buka: http://localhost:8000            (dashboard)
#       http://localhost:8000/docs       (Swagger)
#       http://localhost:8000/app/public/index.html  (frontend)
```

**Alternatif Docker** (PostGIS + Redis + semua proses):

```bash
cp .env.example .env
docker compose -f infra/compose/docker-compose.yml up -d --build
# frontend via nginx: http://localhost:8080
# api:               http://localhost:8000/docs
```

---

## Backfill arsip historis

```bash
cd backend

# USGS & EMSC sejak 2000 (cepat, data lengkap)
python -m app.cli.backfill --start 2000-01-01 --end 2024-12-31 --sumber USGS EMSC

# ISC untuk arsip paling lama (reviewed, teringgal ~2 tahun)
python -m app.cli.backfill --start 1900-01-01 --end 2022-12-31 --sumber ISC

# Resume bila terputus (idempotent, lanjut dari jendela terakhir)
python -m app.cli.backfill --start 1900-01-01 --resume --sumber ISC

# Impor dari CSV FDSN
python -m app.cli.import_csv --file data.csv --sumber USGS
```

Catatan: jendela 30 hari per batch, FDSN otomatis dipecah rekursif bila hasil
mencapai 20.000 baris & jendela > 6 jam. Rate: jeda 0,5 s antar request, retry
backoff 3/6/9 s.

---

## Jadwal pembaruan otomatis

Scheduler (proses terpisah) menjalankan:

| Job | Interval |
|-----|----------|
| Poll realtime (BMKG + FDSN 24 jam) | 45–60 detik |
| Evaluasi bencana | 30 detik |
| Alert terjadwal | 1 menit |
| Cleanup lokasi & retensi | 10 menit |
| Daily update (ISC/USGS/EMSC 2 hari) | tiap hari 01:00 WIB |
| Laporan harian | tiap hari 07:00 WIB |

```bash
cd backend
python -m app.scheduler      # jalankan scheduler
python -m app.worker         # jalankan worker ARQ
python -m app.realtime       # jalankan gateway WS/SSE (port terpisah)
```

Atau via cron job (lihat `.github/workflows/data-refresh.yml`).

---

## Simulasi bencana

```bash
cd backend
python -m app.cli.simulate --skenario gempa_m7        # M7.0 Palu -> DARURAT
python -m app.cli.simulate --skenario tsunami          # M8.0 Mentawai + tsunami
python -m app.cli.simulate --magnitudo 6.5 --lat -6.2 --lon 106.8
```

Di UI admin: menu **Simulasi**.

---

## Testing

```bash
cd backend
pytest tests/unit -q            # unit (parser, filter, dedup, klasifikasi, routing)
pytest tests/integration -q     # integrasi API (auth, simulasi M7, status, dll)
pytest tests/e2e -q             # skenario M7, tsunami, provider down
pytest -q                       # semua
```

Uji beban (opsional): `tests/load/locustfile.py`, `tests/load/ws_stress.py`.

---

## Deploy produksi

1. Siapkan PostgreSQL+PostGIS, Redis, OSRM (lihat `infra/`).
2. Set `.env.prod` (SECRET_KEY kuat, DB_URL Postgres, VAPID keys, SMTP).
3. Build & jalankan:
   ```bash
   docker compose -f infra/compose/docker-compose.yml \
                  -f infra/compose/docker-compose.prod.yml up -d --build
   ```
4. Migrasi: `docker compose exec api alembic upgrade head`
5. Buat admin: `docker compose exec api python -m app.cli.create_admin ...`
6. (Tahap akhir) Kubernetes: `kubectl apply -k infra/k8s/overlays/prod`.

Generate VAPID keys untuk Web Push:

```bash
python -c "from py_vapid import Vapid; v=Vapid(); v.generate_keys(); print(v.private_pem())"
# isi VAPID_PRIVATE_KEY dan VAPID_PUBLIC_KEY (base64url) di .env
```

---

## Struktur folder

```
rutantara/
├── backend/        # FastAPI, domain, ingestion, tasks, cli, tests
├── frontend/       # public, user, admin, pwa, shared
├── infra/          # docker, compose, nginx, k8s, terraform, osrm, monitoring
├── docs/           # arsitektur, api, operasional, privasi, panduan, adr
├── ml/             # kerangka ML (opsional)
└── tools/          # skrip bantu
```

---

## Dokumentasi

- Arsitektur: [`docs/arsitektur/`](docs/arsitektur/)
- API: [`docs/api/`](docs/api/) (Swagger interaktif di `/docs`)
- Operasional & runbook: [`docs/operasional/`](docs/operasional/)
- Privasi & retensi: [`docs/privasi/`](docs/privasi/)
- Panduan pengguna/petugas/admin: [`docs/panduan/`](docs/panduan/)
- Keputusan desain (ADR): [`docs/adr/`](docs/adr/)

---

## Kredit & lisensi

Sumber data: **ISC**, **USGS**, **EMSC**, **BMKG**. Peta: OpenStreetMap.
Lisensi kode: MIT (lihat [LICENSE](LICENSE)).

> Rutantara bukan sistem peringatan resmi. Rujukan resmi: **BMKG** (bmkg.go.id) &
> **BNPB**.

### V4 Resilient GeoHazard Observatory

Panduan lengkap: [GEOHAZARD_V4.md](docs/GEOHAZARD_V4.md). Cache disk publik terpisah dari database pengguna, EMSC, EarthScope, perbandingan katalog, dan inventaris produk USGS. Paket configured menyimpan kredensial pemilik proyek pada `backend/.env` (jangan dibagikan). Endpoint MAGMA terautentikasi tetap perlu mapping resmi.

### V4.1 Hotfix PVMBG

Lihat [GEOHAZARD_V4_1.md](docs/GEOHAZARD_V4_1.md). Laporan gempa dan gerakan tanah kini dapat memakai indeks web publik Badan Geologi ketika MAGMA JSON belum tersedia. Tidak ada perubahan kredensial atau database.
