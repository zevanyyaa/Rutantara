# ADR 0001 — SQLite untuk pengembangan, PostGIS untuk produksi

Status: Diterima
Tanggal: 2026-01-01

## Konteks
Spesifikasi memperbolehkan "dev boleh SQLite dulu lewat DB_URL". PostGIS
dibutuhkan untuk query geometri skala besar di produksi.

## Keputusan
- Skema databasenya portabel: koordinat disimpan sebagai kolom `lat`/`lon`
  (float), geometri opsional lewat PostGIS point/`geom` bila tersedia.
- Dev/test memakai `sqlite+aiosqlite`. Produksi memakai
  `postgresql+asyncpg` + PostGIS (ekstensi via `infra/postgres/init.sql`).
- Geo filtering dilakukan di aplikasi (shapely prepared geometry), bukan
  bergantung pada fungsi PostGIS, agar konsisten di SQLite maupun Postgres.

## Konsekuensi
- Query radius/geo dilakukan di memori/aplikasi (memadai untuk wilayah Indonesia
  dan filter batch ingest). Index `lat/lon` + waktu tetap dipakai.
- Index GiST pada `geom` disediakan di PostGIS untuk kebutuhan lanjutan.
