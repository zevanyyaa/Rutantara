# ADR 0007 — Tsunami: BMKG resmi sebagai sumber utama

Status: Diterima
Tanggal: 2026-01-01

## Konteks
Estimasi tsunami otomatis berisiko menyesatkan bila disamakan dengan peringatan
resmi.

## Keputusan
- Field `Potensi` BMKG adalah sumber utama dan diperlakukan resmi.
- Aturan sendiri (M ≥ 6,5, dangkal, laut) hanya **cadangan**, dan setiap output
  wajib berlabel "estimasi sistem, bukan peringatan resmi".
- ETA dihitung dengan kecepatan gelombang default ~720 km/jam; ditampilkan
  sebagai estimasi, bukan angka resmi.
- Setiap pesan alert & UI memuat disclaimer + rujukan BMKG/BNPB.

## Konsekuensi
- Bila BMKG menyatakan "tidak berpotensi", sistem tidak menaikkan tsunami walau
  aturan cadangan terpenuhi.
