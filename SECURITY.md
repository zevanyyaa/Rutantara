# Kebijakan Keamanan

## Melaporkan kerentanan

Jangan membuka issue publik untuk kerentanan keamanan. Kirim laporan ke
security@rutantara.id dengan detail: deskripsi, langkah reproduksi, dampak, dan
saran mitigasi. Kami berkomitmen merespons dalam 72 jam kerja.

## Praktik keamanan yang diterapkan

- Password disimpan dengan **argon2** (passlib).
- JWT access token berumur pendek + **refresh token rotation**.
- Rate limit per IP/user/API key (slowapi).
- Validasi input ketat via Pydantic.
- Security headers (HSTS, CSP, X-Content-Type-Options, X-Frame-Options).
- CORS dibatasi ke origin terdaftar.
- Audit log untuk semua aksi admin dan akses data lokasi pengguna.
- Enkripsi kolom data sensitif (lokasi) di level aplikasi.
- Minimisasi data dan retensi otomatis (sesuai UU PDP).
- Dependensi dipindai otomatis di CI (`security-scan.yml`).

## Cakupan

Rutantara **bukan** sistem peringatan resmi. Rujukan resmi gempa dan tsunami
adalah BMKG (bmkg.go.id) dan BNPB. Penggunaan operasional harus mengikuti
prosedur instansi terkait.
