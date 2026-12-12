# ADR 0002 — Poligon Indonesia: buffer pesisir sempit (≈65 km)

Status: Diterima
Tanggal: 2026-01-01

## Konteks
Filter wajib membuang gempa di luar wilayah Indonesia (daratan + ZEE). Buffer
laut terlalu lebar (mis. 200 km) menyerap Malaysia/Singapura sehingga gempa
negara tetangga masuk.

## Keputusan
- Poligon daratan + buffer pesisir **0,6° (≈65 km)**. Ini menangkap gempa laut
  dekat pesisir (mis. Mentawai) sekaligus mengecualikan KL/Singapura/PNG.
- Event laut yang lebih jauh tetap bisa lolos lewat **filter teks** (lokasi
  menyebut "Indonesia" tanpa negara lain).
- Untuk produksi, ganti `indonesia.geojson` dengan data ZEE resmi
  (marine­regions.org) resolusi tinggi tanpa mengubah kode.

## Konsekuensi
- Beberapa gempa laut lepas 70–200 km mungkin ditolak; ini konservatif demi
  ketepatan wilayah. Dapat dilonggarkan admin dengan mengganti geodata.
