# ADR 0003 — Deduplikasi lintas sumber & prioritas

Status: Diterima
Tanggal: 2026-01-01

## Konteks
Sumber yang berbeda melaporkan gempa sama dengan sedikit perbedaan waktu/koordinat.

## Keputusan
- Duplikat bila selisih waktu ≤ 15 s **dan** selisih lat/lon ≤ 0,5°.
- Prioritas historis: ISC > USGS > EMSC.
- Prioritas realtime: BMKG > EMSC > USGS.
- Event prioritas lebih tinggi menggantikan yang lebih rendah; semua sumber asal
  dicatat di tabel `gempa_sumber` agar jejak asal tidak hilang.

## Konsekuensi
- Pencarian duplikat terhadap DB memakai window waktu ±15 s dan bounding box
  koordinat ±0,5° (query indexable).
- Dedup dalam batch dilakukan sebelum persist untuk efisiensi.
