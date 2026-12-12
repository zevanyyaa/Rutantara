# Scaling

## API
- Stateless → tambah replika di belakang Nginx/Ingress.
- Gunicorn multi-worker (`-w 4`) per pod.

## Realtime
- Stateless dengan Redis pub/sub untuk fan-out.
- Scale horizontal; gunakan sticky session bila perlu.

## Scheduler
- **Single instance** (leader) agar job tidak dobel.
- Untuk HA: leader election eksternal (mis. via Redis lock) atau aktif/pasif.

## Worker
- Scale horizontal sesuai beban backfill/alert.

## Database
- Index penting: `gempa(waktu_utc)`, `gempa(magnitudo)`, `gempa(wilayah)`.
- Partisi `gempa` per tahun untuk arsip besar.
- Read replica untuk query arsip/analitik.

## Redis
- `maxmemory 512mb`, `allkeys-lru`; pisahkan DB untuk cache vs antrean.
