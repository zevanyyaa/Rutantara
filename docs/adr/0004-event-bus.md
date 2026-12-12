# ADR 0004 — Event bus in-process + Redis pub/sub

Status: Diterima
Tanggal: 2026-01-01

## Konteks
SSE dan WebSocket perlu menerima event gempa/bencana tanpa polling DB.

## Keputusan
- `core.events.bus` menyediakan pub/sub in-process dengan antrean per klien
  (SSE) dan broadcast ke WS manager.
- Setiap publish juga di-relay ke Redis (`rutantara:gempa`) untuk fan-out antar
  proses/pod (api → realtime). Bila Redis tidak tersedia, sistem tetap jalan
  single-proses (dev/test).

## Konsekuensi
- Konsumen SSE memakai queue dengan backpressure (drop bila penuh) untuk
  mencegah kebocoran memori pada klien lambat.
- Redis bersifat opsional untuk dev, wajib di produksi multi-pod.
