# Kebijakan Privasi (ringkas)

Rutantara memproses data pribadi sesuai **UU No. 27/2022 tentang Pelindungan Data
Pribadi (UU PDP)**.

## Data yang dikumpulkan
- **Akun**: email, nama, telepon (opsional), password (hash argon2).
- **Profil**: alamat, koordinat rumah, kontak darurat (opsional).
- **Lokasi live**: hanya saat bencana BESAR/DARURAT & dengan konsen eksplisit.
- **Laporan**: laporan gempa dirasakan, check-in keluarga, SOS.
- **Teknis**: log akses, audit (akun admin/petugas).

## Dasar pemrosesan
- Konsen eksplisit (lokasi, alert push/email).
- Kepentingan keselamatan publik saat bencana (terbatas).

## Prinsip
- **Minimisasi**: hanya data yang diperlukan.
- **Pembatasan tujuan**: lokasi hanya untuk fitur kebencanaan.
- **Retensi**: lokasi live dihapus otomatis (TTL & retensi 24 jam; saat bencana
  selesai).
- **Keamanan**: enkripsi transport (TLS), hash password, audit akses lokasi.

## Hak subjek data
- Akses & perbarui profil (halaman Profil).
- Menarik konsen kapan saja.
- Menghapus akun (anonimisasi data pribadi) — `DELETE /auth/akun`.

## Kontak
privacy@rutantara.id
