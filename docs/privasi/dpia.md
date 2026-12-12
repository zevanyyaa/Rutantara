# DPIA — Data Protection Impact Assessment (ringkas)

## 1. Deskripsi pemrosesan
Rutantara memantau gempa dan memberikan peringatan, safe routing, serta opsi
berbagi lokasi saat bencana. Melibatkan data lokasi (sensitif) dan akses oleh
petugas.

## 2. Kebutuhan & proporsionalitas
- Pemrosesan lokasi **hanya** saat bencana besar/darurat, atas konsen eksplisit,
  dan berdurasi singkat (TTL). Proporsional untuk keselamatan jiwa.

## 3. Risiko utama
| Risiko | Dampak | Mitigasi |
|--------|--------|----------|
| Penyalahgunaan posisi oleh petugas | Tinggi | Audit wajib tiap akses; scope wilayah; RBAC |
| Kebocoran data lokasi | Tinggi | TTL, agregasi anonim, enkripsi transport |
| Retensi berlebih | Sedang | Purge otomatis; retention_purge |
| Akses tidak sah | Tinggi | Auth JWT + rate limit + argon2 |

## 4. Tindakan
- Konsen granular & dapat ditarik.
- Audit `view_location` per akses.
- Default tanpa lokasi; opt-in.
- Uji pemulihan & monitoring (Prometheus/Grafana/Loki).

## 5. Kesimpulan
Risiko residual dapat diterima dengan mitigasi di atas. Ditinjau berkala oleh
DPO dan tim keamanan.
