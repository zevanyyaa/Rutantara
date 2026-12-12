# V3 — GeoHazard Observatory (12 Desember 2026)

- Redesain public landing page desktop/mobile/dark; dashboard multi-feed, peta, analitik, laporan geologi, arsip dan kesiapsiagaan.
- Gateway BMKG/USGS/CAP dengan cache, sumber dan timestamps, konfigurasi MAGMA JSON/login/WMS/lookup serta proxy media.
- Perbaikan timestamp ISO 8601 BMKG pada ingestion lama; ekspor CSV dengan waktu UTC dan mitigasi formula injection.
- Status warga tidak menyatakan aman ketika data tidak tersedia; teks potensi tsunami ditampilkan verbatim.
- Routing V2 dipertahankan; tidak ada migrasi DB baru. Uji fixture terisolasi, bukan verifikasi integrasi live.

# Changelog

Semua perubahan penting pada proyek ini didokumentasikan di file ini.
Format mengikuti [Keep a Changelog](https://keepachangelog.com/id/1.1.0/).

## [Unreleased]

### Ditambahkan
- Skeleton repositori, konfigurasi, dan dokumentasi.
- Ingesti FDSN (ISC/USGS/EMSC), BMKG, EMSC WebSocket, dan USGS feed.
- Normalisasi, deduplikasi lintas sumber, filter poligon Indonesia.
- API publik gempa, arsip, statistik, ekspor CSV, SSE, status sumber.
- Frontend publik: peta realtime + arsip.
- Autentikasi JWT + RBAC + notifikasi Web Push.
- Domain kebencanaan: klasifikasi level, tsunami, dampak, lifecycle.
- Safe routing (OSRM + fallback), titik aman, halaman rute & pesisir.
- Alerting berlapis (Web Push, email, interface kosong SMS/WA/Telegram).
- Live location (konsen, TTL, audit, retensi) + dashboard admin.
- Laporan warga, check-in keluarga, integrasi API key/webhook.
- Observability (Prometheus, Grafana, Loki), CI/CD, dokumentasi.

## V4.0.0 — Resilient GeoHazard Observatory

- Persistent normalized public snapshot cache (SQLite + RAM), per-source TTL, bounded fallback, quota, prewarm, retry backoff and health metrics.
- Bearer MAGMA expiry hints and direct token configuration; official endpoint mappings remain required.
- EMSC regional FDSN feed, EarthScope station metadata layer, USGS event-product inventory, mutually unique cross-catalog comparison.
- Public dashboard browser snapshots and observatory section below the map. Routing V2 retained.
- See `docs/GEOHAZARD_V4.md` for operation, test limitations, source attribution and cache rules.

## V4.1.0 - Hotfix laporan PVMBG

- Tambah indeks publik Badan Geologi, cache disk 30 menit dan stale fallback maksimal 7 hari; sumber dan status API MAGMA tetap terpisah.
- Referensi laporan historis jika sumber offline; tidak masuk peta/routing atau dianggap peringatan aktif.
- Perbarui laporan, label sumber, versi aset dan service worker.
