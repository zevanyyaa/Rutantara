# Profil OSRM (graf terpisah per mode)

OSRM memilih akses jalan saat `osrm-extract`, bukan saat mengganti kata `foot`/`car` pada URL. Bangun graf `foot`, `bike`, dan `car` terpisah jika mode tersebut ingin digunakan. `infra/osrm/build.sh indonesia foot` membangun graf kaki pada `infra/osrm/regions/foot/map.osrm` jika executable OSRM tersedia pada host. Untuk Docker, lihat `docs/ROUTING_LOCAL.md`.

| Mode | Lua | Path graf | Port host |
| --- | --- | --- | --- |
| foot | foot.lua | foot/map.osrm | 5000 |
| bike | bicycle.lua | bike/map.osrm | 5001 |
| car | car.lua | car/map.osrm | 5002 |

Isi `OSRM_FOOT_URL`, `OSRM_BIKE_URL`, `OSRM_CAR_URL` sesuai server yang benar. `OSRM_URL` lama hanya dipakai untuk `OSRM_DEFAULT_PROFILE`. Jangan mengarahkannya ke graf berbeda. Tanpa graf yang sesuai, tidak ada rute aman yang ditampilkan.
