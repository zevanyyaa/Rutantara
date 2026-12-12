# ADR 0005 — Live location berbasis konsen + TTL

Status: Diterima
Tanggal: 2026-01-01

## Konteks
Berbagi posisi real-time berisiko privasi. Harus dibatasi dan diaudit.

## Keputusan
- Live location hanya aktif bila **semua** terpenuhi:
  1. konsen `lokasi` dan `lokasi_bencana` disetujui,
  2. ada bencana aktif berlevel BESAR/DARURAT,
  3. user berada di area bencana.
- Posisi disimpan di `live_lokasi` dengan `expires_at` (TTL default 300 s).
- Data dihapus saat bencana diakhiri dan via `retention_purge` (24 jam).
- Setiap akses petugas/admin ke posisi tercatat di `audit_log` (`view_location`).
- Mode agregasi (grid anonim) disediakan untuk kepadatan massa.

## Konsekuensi
- WS `/ws/lokasi` menolak (close/require consent) bila aturan tidak terpenuhi.
- Peta live admin menampilkan kosong saat tidak ada bencana besar/darurat.
