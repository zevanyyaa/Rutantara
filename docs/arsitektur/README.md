# Arsitektur Rutantara

## Komponen

| Komponen | Proses | Tanggung jawab |
|----------|--------|----------------|
| API | `app.main:app` | REST, auth, orkestrasi domain |
| Ingesti | scheduler/worker | fetch → filter → normalize → dedup → persist |
| Domain | library | classifier, tsunami, impact, routing, alerting, location |
| Realtime | `app.realtime` | WebSocket (/ws/*), SSE (/stream) |
| Scheduler | `app.scheduler` | APScheduler: poll, evaluasi, cleanup, daily |
| Worker | `app.worker` | ARQ: backfill, kirim alert, poll berat |
| DB | PostgreSQL+PostGIS | data primer (geom GiST) |
| Cache/Queue | Redis | cache, pub/sub, antrean, rate-limit |

## Alur data

1. **Ingesti**: fetcher menarik data dari sumber (FDSN/BMKG/EMSC WS/USGS feed).
2. **Geo filter**: poligon Indonesia (shapely prepared) + filter teks negara lain.
3. **Normalize**: skema seragam (`NormalizedEvent`).
4. **Dedup**: dalam batch & terhadap DB (≤15 s, ≤0.5°), prioritas per sumber.
5. **Persist**: `gempa` + `gempa_sumber` (jejak asal).
6. **Event bus**: publish `gempa.baru` → SSE/WS + evaluasi bencana.

## Diagram modul backend

```
app/
├── api/          HTTP + WS
├── core/         security, permissions, consent, events, middleware
├── domain/       disaster, routing, alerting, location, geo, crowd
├── ingestion/    fetchers, parsers, normalize, dedup, geo_filter, pipeline, backfill
├── repositories/ akses DB
├── services/     orkestrasi
├── models/       SQLAlchemy
├── schemas/      Pydantic
├── tasks/        job async
├── realtime/     ws_manager, broadcaster
├── cli/          backfill, create_admin, seed, simulate, purge, import_csv
└── utils/        waktu, jarak, cache, csv, pagination, ids, metrics
```

## Skema data (ringkas)

- `gempa` (+ index waktu, magnitudo, wilayah, lat/lon) & `gempa_sumber`.
- `bencana` & `level_history` (lifecycle).
- `alert` & `alert_delivery` (delivery tracker).
- `users`, `refresh_tokens`, `email_tokens`, `konsen`, `push_subscriptions`, `perangkat`.
- `live_lokasi` (TTL) & `lokasi_agregat` (anonim).
- `titik_aman`, `zona`, `laporan`, `checkin_keluarga`, `kontak_keluarga`.
- `instansi`, `api_key`, `webhook`, `audit_log`, `pengaturan`, `sumber_status`, `rute_cache`.

## Skalabilitas

- API & realtime stateless → horizontal scale di belakang Nginx.
- Scheduler single instance (leader) untuk menghindari duplikasi job.
- Worker ARQ horizontal untuk backfill/alert berat.
- Redis pub/sub untuk fan-out event antar pod realtime.
