# Runbook Insiden

## Sumber data down
1. Cek `/api/v1/sumber/status` dan halaman admin **Sumber**.
2. Cek log: `docker compose logs scheduler | grep fetch`.
3. Sumber tetap terpisah; satu down tidak menghentikan sistem.
4. Jika feed berhenti > 1 jam, alert `FeedBerhenti` (Prometheus) menyala.
5. Manual trigger backfill: `POST /admin/sumber/backfill`.

## API down / error 5xx
1. Cek `/api/v1/health` (db, redis).
2. Cek log API (JSON) untuk stack trace.
3. Restart: `docker compose restart api` (rolling bila multi-replica).
4. Jika DB penuh: cek disk, vacuum, retensi.

## Alert gagal terkirim
1. Cek `/admin/alert/{id}/delivery` (status per penerima).
2. Cek kredensial VAPID/SMTP di .env.
3. `retry_delivery` berjalan tiap 10 menit.

## Bencana besar (aktivasi)
1. Pastikan level naik otomatis (evaluasi tiap 30 detik).
2. Petugas buka **Peta Live** (akses diaudit).
3. Kirim alert via composer; pantau delivery.
4. Saat aman: **Akhiri** bencana → lokasi live dihapus.

## Insiden privasi (dugaan kebocoran lokasi)
1. Cek `audit_log` aksi `view_location` & login anomali.
2. Cabut sesi user (`refresh_tokens`) jika perlu.
3. Aktifkan `purge --lokasi --semua`.
4. Laporkan ke DPO (privacy@rutantara.id).
