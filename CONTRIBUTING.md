# Panduan Berkontribusi

Terima kasih telah berkontribusi pada Rutantara.

## Alur kerja

1. Fork & buat branch fitur: `feat/nama-fitur` atau `fix/nama-bug`.
2. Tulis kode mengikuti gaya yang ada (ruff + black).
3. Tambahkan test untuk perubahan perilaku.
4. Pastikan `make test` dan `make lint` lulus.
5. Ajukan Pull Request dengan deskripsi jelas.

## Standar kode

- Python 3.11+ dengan tipe hint.
- Baris maksimum 100 karakter.
- Semua teks antarmuka dalam Bahasa Indonesia.
- Logika domain di `backend/app/domain`, akses data di `repositories`.

## Menambah sumber data baru

Ikuti pola `backend/app/ingestion/fetchers/base.py`. Implementasikan
`async def fetch(...)` yang mengembalikan daftar `RawEvent`, lalu daftarkan di
`pipeline.py`. Tambahkan test parser pada `tests/unit`.

## Menambah migrasi

```bash
cd backend
alembic revision --autogenerate -m "deskripsi"
alembic upgrade head
```

## Keputusan desain

Catat keputusan arsitektur pada `docs/adr/` menggunakan format ADR.
