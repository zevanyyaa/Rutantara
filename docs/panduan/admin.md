# Panduan Admin

Admin **tidak bisa mendaftar sendiri**; dibuat via CLI:

```bash
python -m app.cli.create_admin --email admin@rutantara.id --nama Administrator
```

## Menu admin
- **Pengguna**: ubah role/aktif.
- **Instansi**: kelola organisasi.
- **Titik Aman** & **Zona**: CRUD + editor poligon.
- **Integrasi**: buat API key & daftar webhook.
- **Audit**: log aksi & akses lokasi.
- **Kesehatan**: status sistem & sumber.
- **Pengaturan**: ambang level, radius, retensi.

## Pengaturan level
Key `level_thresholds` (JSON): `besar_mag`, `darurat_mag`, `besar_depth_km`,
`darurat_shallow_km`, `darurat_near_coast_km`.

## Simulasi
Menu **Simulasi** (juga `python -m app.cli.simulate`).

## Operasional
- Backfill: **Sumber** → trigger.
- Purge retensi: `python -m app.cli.purge --semua|--expired|--retensi`.

## Keamanan
- Ganti SECRET_KEY produksi & VAPID keys.
- Monitor audit untuk akses lokasi tak wajar.
