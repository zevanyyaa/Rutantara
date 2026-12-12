# API Rutantara

Prefix: `/api/v1`. Dokumentasi interaktif: `/docs` (Swagger) dan `/redoc`.
Skema OpenAPI: `/openapi.json` (atau hasilkan via `tools/gen-openapi.sh`).

## Publik

| Metode | Path | Keterangan |
|--------|------|------------|
| GET | `/gempa/terbaru` | Gempa terbaru (opsional `realtime=true`) |
| GET | `/gempa` | Daftar/arsip (filter start, end, minMag, maxMag, minDepth, maxDepth, bbox, sumber, wilayah, page, size, sort) |
| GET | `/gempa/stats` | Statistik agregat (`group=hari|bulan|tahun`) |
| GET | `/gempa/export.csv` | Ekspor CSV streaming |
| GET | `/sumber/status` | Status tiap sumber |
| GET | `/batas` | GeoJSON batas Indonesia (disederhanakan) |
| GET | `/stream` | SSE gempa baru |
| GET | `/health`, `/metrics` | Kesehatan & metrik Prometheus |

## Auth

`POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/verify`,
`/auth/reset`, `/auth/reset/konfirmasi`, `DELETE /auth/akun`.

## User (login)

`GET/PUT /user/me`, `/user/kontak`, `/user/konsen`,
`GET /user/status`, `GET /user/riwayat`, `POST /user/push/subscribe`,
`POST /user/perangkat`, `GET /user/rute/aman`, `GET /user/titik-aman/terdekat`,
`GET /user/pesisir/status`, `POST /user/lapor`, `POST /user/checkin`,
`WS /ws/lokasi`, `WS /ws/notif`.

## Admin/Petugas

`GET /admin/dashboard`, CRUD `/admin/users|instansi|titik-aman|zona|apikey`,
`GET/PATCH /admin/bencana`, `POST /admin/alert`, `GET /admin/alert/estimasi-penerima`,
`GET /admin/alert/{id}/delivery`, `GET/PATCH /admin/laporan`, `GET /admin/audit`,
`GET/PUT /admin/settings`, `POST /admin/sumber/backfill`, `GET /admin/sumber/error`,
`POST /admin/simulasi`, `WS /ws/admin/live`.

## Integrasi (API key)

`GET /integrasi/gempa` (header `X-API-Key`), `POST /integrasi/webhook`.

## Rate limit

Per IP/user/API key. Endpoint auth dibatasi lebih ketat. Respons `429` saat limit
terlampaui.
