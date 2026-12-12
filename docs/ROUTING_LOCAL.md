# Rutantara — perbaikan routing lokal

## 1. Masalah yang ditemukan

- Kandidat sebelumnya diambil dari seluruh database Indonesia tanpa jarak maksimum. Prioritas jenis dan kapasitas juga dapat mengalahkan jarak lokal. Database dalam arsip asli memiliki **7 titik aktif, semua `sumber=demo`**; `backend/data/geo/titik_aman.geojson` memiliki 8 titik `contoh`. Itu bukan katalog evakuasi resmi.
- Indeks respons `/table` OSRM salah: matriks untuk `sources=0&destinations=1;2;...` memiliki kolom `0..N-1`. Sel `null` dulu menjadi jarak nol/durasi sangat besar. Kandidat gagal dapat tetap dipilih dan tidak memiliki geometri.
- `/route` sebelumnya hanya dipanggil untuk beberapa kandidat awal, tidak memeriksa jarak snap atau batas area. Fallback garis lurus tampil sebagai jalur. Risiko terutama dihitung dari tujuan, bukan sepanjang jalur.
- UI menyimpan asal dari permintaan pertama, otomatis mengambil lokasi profil ketika GPS gagal, memakai cache lama, dan membuka mesin navigasi lain yang dapat memilih jalur berbeda.

## 2. Perilaku baru

| Mode | Radius asal (default) | Jarak jalan + akses maksimum* |
| --- | ---: | ---: |
| Jalan kaki | 2 km | 4 km |
| Sepeda | 4 km | 8 km |
| Mobil | 5 km | 10 km |
| Tsunami | maksimal 2 km | maksimal 4 km |

* Juga dibatasi maksimum 3x jarak langsung (dengan kelonggaran 500 m untuk titik yang sangat dekat). Semua koordinat geometri harus tetap dalam radius; titik snap awal/akhir maksimum 75 m. Nilai ini adalah batas operasional konservatif yang dapat dikonfigurasi, bukan rekomendasi BPBD/BMKG.

Jika file batas kabupaten/kota tersedia, seluruh garis termasuk segmen harus berada dalam poligon yang mencakup asal. Tidak ada pencarian lintas wilayah secara diam-diam. Jika file tidak tersedia, radius saja berlaku. Untuk mewajibkan batas kota administratif, pasang file yang benar dan atur `ROUTE_REQUIRE_ADMIN_BOUNDARY=true`. Tanpa batas yang mencakup asal, API akan memberi status `wilayah_tidak_tersedia`.

Pemilihan jenis tidak dialihkan diam-diam ke jenis lain. Titik umum dan demo tidak otomatis digunakan. Mode tsunami mengeluarkan titik yang berada dalam zona tsunami estimasi dan rute yang kembali memasuki zona setelah keluar. Data gedung OSM dan zona gempa dipakai sebagai estimasi paparan sepanjang jalur, bukan bukti jalan aman. Cek lapangan/penutupan jalan dan pengumuman resmi tetap diperlukan. Jalur dari pin ke titik snap belum diverifikasi dan tidak digambar sebagai konektor jalan.

API `GET /api/v1/user/rute/aman` tetap memakai `utama` dan `alternatif`, tetapi `utama` dapat `null`. Status baru: `ok`, `tidak_ada_titik`, `tidak_ada_rute`, `routing_tidak_tersedia`, `wilayah_tidak_tersedia`, `mode_tidak_valid` (mode invalid pada HTTP divalidasi 422). Respons menyertakan `pesan`, `radius_km`, `wilayah`, `jumlah_kandidat`. Klien wajib memperlakukan `utama=null` sebagai kondisi tanpa rute, bukan gagal diam-diam. Hasil navigasi tidak memakai cache lama/offline.

## 3. Cara menerapkan ke project yang sudah ada

**Disarankan:** ekstrak `rutantara_patch_routing.zip` ke root project lama, setujui overwrite file kode. Patch tidak mengandung `.env`, database, cache, atau data pribadi. Backup project dahulu. Bila menggunakan arsip full source, salin kembali `.env` dan database milik sendiri dari project lama; jangan mengganti database produksi. Tidak ada migrasi skema baru.

Tambah pengaturan baru dari `.env.example` ke `.env` bila perlu. Jika OSRM lama memakai `car.lua`, jangan gunakan URL tersebut sebagai `foot`: buat ulang graf kaki. Restart proses API, hard refresh browser (Ctrl+F5); bila PWA menyimpan versi lama, unregister service worker lama dan hapus cache situs (akan menghapus cache lokal; login kembali bila perlu).

## 4. Isi titik evakuasi lokal (wajib untuk penggunaan nyata)

Pilih menu admin **Titik Aman**. Masukkan lokasi kota atau GPS, pilih radius 1/2/5 km, lalu **Cari kandidat**. Pencarian Overpass hanya mengambil objek OSM dengan tag `emergency=assembly_point` atau `emergency=evacuation_center`; hasil belum diverifikasi dan tidak langsung muncul di rute warga. Pilih kandidat, periksa koordinat, akses masuk, status dan kelayakannya dengan BPBD/pengelola, lengkapi data, baru konfirmasi dan simpan. Tambahkan titik dari BPBD secara manual jika OSM tidak memiliki cakupan. Rute warga hanya memakai titik aktif yang dicatat admin/sumber resmi atau impor yang ditinjau.

Untuk impor massal dari GeoJSON resmi yang telah diperiksa (koordinat WGS84/EPSG:4326, lon lalu lat, properti `nama`, `jenis`, `sumber`, serta opsional `wilayah`, `alamat`, `elevasi_m`, `kapasitas`):

```powershell
cd backend
python scripts/import_titik_aman.py --file data/geo/titik_aman_resmi.geojson --verified
```

Tanpa `--verified`, data diimpor sebagai tidak aktif. Jalankan ulang dengan `--verified` setelah review untuk mengaktifkan baris yang cocok. Jangan menjalankan dengan dataset contoh untuk penggunaan nyata. Jika perlu uji demo saja, `ROUTE_ALLOW_DEMO_POINTS=true` mengizinkan titik contoh yang sudah aktif di database, tetap dibatasi radius dan validasi OSRM. Matikan lagi setelah simulasi. Data contoh bukan lokasi evakuasi yang dapat diandalkan.

## 5. Pasang graf OSRM yang benar

Arsip asli tidak membawa ekstrak `.osm.pbf` atau graf `.osrm`. Backend hanya dapat menavigasi jika server OSRM hidup dan ekstrak mencakup asal/tujuan. Siapkan ekstrak OSM daerah yang diperlukan; ekstrak nasional jauh lebih besar. Contoh Windows PowerShell dari root project (Docker Desktop aktif), simpan file PBF yang telah diperoleh sebagai `infra/osrm/regions/area.osm.pbf`.

```powershell
New-Item -ItemType Directory -Force infra/osrm/regions/foot
Copy-Item infra/osrm/regions/area.osm.pbf infra/osrm/regions/foot/map.osm.pbf
$osm = (Resolve-Path infra/osrm/regions).Path
# Bangun graf jalan kaki
 docker run --rm -v "${osm}:/data" osrm/osrm-backend osrm-extract -p /opt/foot.lua /data/foot/map.osm.pbf
 docker run --rm -v "${osm}:/data" osrm/osrm-backend osrm-partition /data/foot/map.osrm
 docker run --rm -v "${osm}:/data" osrm/osrm-backend osrm-customize /data/foot/map.osrm
 docker run --rm -p 5000:5000 -v "${osm}:/data" osrm/osrm-backend osrm-routed --algorithm mld /data/foot/map.osrm
```

Untuk mode sepeda dan mobil, gunakan folder `bike`/`car`, profil `/opt/bicycle.lua`/`/opt/car.lua`, dan port host `5001`/`5002`. Untuk API yang berjalan langsung pada host Windows, atur `.env`:

```dotenv
OSRM_ENABLED=true
OSRM_DEFAULT_PROFILE=foot
OSRM_URL=http://localhost:5000
OSRM_FOOT_URL=http://localhost:5000
# Isi hanya bila server dengan graf yang sesuai hidup:
OSRM_BIKE_URL=
OSRM_CAR_URL=
ROUTE_FOOT_RADIUS_KM=2
ROUTE_REQUIRE_ADMIN_BOUNDARY=false
ROUTE_ALLOW_DEMO_POINTS=false
```

Jika API di Docker Compose, gunakan `docker compose -f infra/compose/docker-compose.yml --profile routing up -d --build` setelah graf `foot/map.osrm` siap. Compose menggunakan nama service `osrm`, bukan `localhost`. Opsional mode lain: bangun graf, jalankan profile `routing-bike`/`routing-car` dan set `OSRM_CONTAINER_BIKE_URL=http://osrm-bike:5000` serta `OSRM_CONTAINER_CAR_URL=http://osrm-car:5000` pada environment Compose. Jangan menggunakan satu URL graf mobil untuk semua mode. `build.sh` juga tersedia untuk host/container yang menyediakan executable OSRM.

## 6. Batas kota/kabupaten yang akurat (opsional, disarankan)

Sediakan `backend/data/geo/batas_administrasi.geojson` dengan FeatureCollection Polygon/MultiPolygon WGS84. Setiap feature perlu `properties.nama` (atau `name`/`wilayah`), ID/kode unik disarankan. Gunakan sumber batas resmi atau yang telah diverifikasi, bukan `wilayah.geojson` bawaan yang berupa pembagian pulau kasar. Jangan memakai contoh poligon buatan di produksi. Set `ROUTE_REQUIRE_ADMIN_BOUNDARY=true` jika perjalanan lintas batas administratif harus dilarang. Jika file ada namun tidak meliputi lokasi asal, sistem juga tidak akan melewati pemeriksaan batas.

## 7. Pemeriksaan pengembangan

```powershell
cd backend
python -m pytest tests/unit/test_routing.py tests/unit/test_routing_local.py -q
```

Dalam lingkungan penyuntingan, 25 pengujian routing (termasuk 18 kasus regresi baru) lulus dengan OSRM simulasi dan logger shim terpisah dari project; fixture database global dilewati karena `aiosqlite`/`structlog` tidak tersedia, instalasi dependensi gagal karena jaringan container. Kompilasi Python dan pemeriksaan sintaks JS dilakukan. Pengujian live OSRM, Overpass, browser, database/API lengkap, dan validasi keselamatan lapangan belum dilakukan. Uji kembali dengan dependensi asli dan data/graf daerah nyata sebelum deployment.

Rujukan API OSRM: https://project-osrm.org/docs/v26.6.1/http.html
