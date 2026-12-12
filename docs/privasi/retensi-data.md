# Kebijakan Retensi Data

| Data | Retensi | Mekanisme |
|------|---------|-----------|
| Lokasi live (`live_lokasi`) | TTL 300 s; purged tiap 10 menit | `cleanup_location` |
| Lokasi bencana selesai | ≤ 24 jam setelah selesai | `retention_purge` |
| Token refresh | s.d. kedaluwarsa (30 hari) | revoke otomatis |
| Token email | 48 jam (verify) / 60 menit (reset) | `used`/expiry |
| Laporan warga | disimpan (historis) | admin dapat hapus |
| Audit log | ≥ 1 tahun (kebijakan internal) | — |
| Data akun terhapus | dianonimkan, bukan hard-delete | `soft_delete` |

Penghapusan lokasi saat bencana dinyatakan selesai dijalankan otomatis oleh
`BencanaService.akhiri` dan scheduler.
