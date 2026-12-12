# Backup & Restore

## Backup PostgreSQL
```bash
# Logical dump harian
pg_dump -h db -U rutantara -Fc rutantara > rutantara_$(date +%F).dump
# Simpan ke object storage (terenkripsi)
```

## Restore
```bash
pg_restore -h db -U rutantara -d rutantara --clean rutantara_2026-01-01.dump
```

## Redis
- Cache/antrean bersifat sementara; tidak perlu backup ketat.
- Konfigurasi: `infra/redis/redis.conf` (`save 900 1`).

## Geodata
- `backend/data/geo/*.geojson` disimpan di repo / S3.
- Regenerasi: `python scripts/prepare_geojson.py`.

## Uji pemulihan
- Lakukan restore ke DB staging bulanan, verifikasi:
  `SELECT count(*) FROM gempa;` dan endpoint `/api/v1/gempa/terbaru`.
