"""Siapkan berkas GeoJSON dasar (Indonesia, wilayah, pesisir, zona).

Membuat poligon kasar namun representatif untuk Indonesia (daratan + ZEE),
menggabungkannya dengan poligon wilayah per grup pulau. Keluaran ditulis ke
backend/data/geo/. Untuk produksi, ganti dengan data BNPB/InaRISK/marineregions
resolusi tinggi.

Jalankan:
    python scripts/prepare_geojson.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from shapely.geometry import MultiPolygon, Polygon, mapping
    from shapely.ops import unary_union
except ImportError:  # pragma: no cover
    print("Butuh shapely: pip install shapely", file=sys.stderr)
    raise

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "geo"

# ---------------------------------------------------------------------------
# Koordinat kasar tiap kelompok pulau (lon, lat). Cukup untuk filter kasar;
# setiap event tetap diuji terhadap poligon sesungguhnya.
# ---------------------------------------------------------------------------

SUMATRA = [
    (95.2, 5.6), (97.5, 5.2), (98.7, 3.8), (100.3, 2.2), (103.0, 1.2),
    (104.6, -1.0), (106.0, -3.0), (105.8, -5.9), (104.5, -5.8),
    (102.3, -4.5), (100.4, -2.9), (98.7, -1.7), (96.4, -0.5),
    (95.3, 1.6), (94.9, 3.2), (94.8, 5.0),
]

JAVA = [
    (105.1, -5.9), (106.5, -5.9), (108.5, -6.0), (111.0, -6.7),
    (114.4, -7.6), (114.5, -8.7), (112.0, -8.9), (109.5, -8.3),
    (107.5, -7.8), (106.0, -7.0), (105.0, -6.4),
]

BALI_NT = [
    (114.4, -7.9), (115.7, -8.0), (117.5, -8.1), (120.0, -8.2),
    (122.9, -8.0), (124.5, -9.0), (125.2, -10.2), (122.5, -10.5),
    (120.5, -9.9), (118.0, -9.3), (116.0, -9.0), (114.5, -8.7),
]

KALIMANTAN = [
    (108.9, 1.0), (109.6, 2.0), (111.5, 2.5), (114.5, 3.5), (117.5, 4.3),
    (119.0, 3.0), (118.5, 1.0), (119.0, -1.0), (118.0, -3.5), (116.0, -4.2),
    (114.5, -3.8), (112.0, -3.5), (110.0, -2.5), (109.0, -1.0), (108.8, 0.0),
]

SULAWESI = [
    (118.8, 1.0), (119.5, 2.0), (121.0, 2.0), (124.5, 1.5), (125.2, 1.5),
    (124.6, 0.5), (124.0, -1.0), (121.5, -2.0), (121.5, -4.0), (120.5, -5.6),
    (119.5, -5.5), (119.0, -3.5), (118.8, -2.0), (120.0, -0.5), (118.5, 0.5),
    (118.5, 0.8),
]

MALUKU = [
    (124.5, -6.5), (127.0, -7.0), (130.0, -7.5), (132.0, -8.0), (132.5, -6.0),
    (130.5, -3.0), (130.0, -1.5), (128.0, -1.0), (127.0, 1.0), (126.0, 1.5),
    (125.0, -1.0), (124.5, -3.0), (125.5, -5.0), (125.5, -6.0),
]

PAPUA = [
    (130.0, -8.0), (134.0, -8.5), (138.0, -9.0), (141.0, -9.0), (141.0, -2.5),
    (140.0, -2.0), (138.0, -1.5), (135.0, -0.5), (133.5, -0.5), (132.0, -2.5),
    (131.0, -4.0), (131.5, -5.5), (133.0, -6.5), (132.0, -8.0), (130.0, -8.0),
]

# Perkiraan area laut/ZEE (poligon lebar di sekitar ancaman). Kita buat kelauatan
# sebagai selisih bbox Indonesia dengan gabungan daratan agar juga menangkap
# event di laut lepas dekat pesisir. Untuk kesederhanaan and ketahanan, event tes
# dilakukan: di daratan OR di dalam klaster pulau geometri (termasuk buffer laut).
GROUP_DEFS = {
    "Sumatra": SUMATRA,
    "Jawa": JAVA,
    "Bali-Nusa Tenggara": BALI_NT,
    "Kalimantan": KALIMANTAN,
    "Sulawesi": SULAWESI,
    "Maluku": MALUKU,
    "Papua": PAPUA,
}


def _poly(coords: list[tuple[float, float]]) -> Polygon:
    p = Polygon(coords)
    if not p.is_valid:
        p = p.buffer(0)
    return p


def _fc(features: list[dict]) -> dict:
    return {"type": "FeatureCollection", "features": features}


def _feature(geom, props: dict) -> dict:
    return {"type": "Feature", "properties": props, "geometry": mapping(geom)}


def build() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    region_polys = {k: _poly(v) for k, v in GROUP_DEFS.items()}

    # Daratan gabungan + zona laut dekat pesisir (buffer ~ 65 km = ~0.6 derajat).
    # Buffer sengaja dipertahankan sempit agar tidak menyerap wilayah negara
    # tetangga (Malaysia/Singapura). Event laut lepas yang jauh ditangani lewat
    # perkiraan jarak ke pesisir, bukan perluasan poligon.
    daratan = unary_union(list(region_polys.values()))
    coastal = daratan.buffer(0.6, join_style="round")
    indonesia = unary_union([daratan, coastal])
    if indonesia.geom_type == "Polygon":
        indonesia_geom = MultiPolygon([indonesia])
    else:
        indonesia_geom = indonesia

    # indonesia.geojson
    with (DATA_DIR / "indonesia.geojson").open("w", encoding="utf-8") as f:
        json.dump(_fc([_feature(indonesia_geom, {"nama": "Indonesia", "tipe": "daratan_zee"})]),
                  f, ensure_ascii=False)

    # versi disederhanakan untuk frontend overload
    simplified = indonesia_geom.simplify(0.15, preserve_topology=True)
    with (DATA_DIR / "indonesia_simplified.geojson").open("w", encoding="utf-8") as f:
        json.dump(_fc([_feature(simplified, {"nama": "Indonesia"})]), f, ensure_ascii=False)

    # wilayah.geojson (grup pulau + laut lepas)
    wfeats = []
    for name, geom in region_polys.items():
        wfeats.append(_feature(geom, {"wilayah": name}))
    # laut/lepas pantai = indonesia minus daratan (kasar)
    laut = coastal.difference(daratan)
    if not laut.is_empty:
        laut_geom = MultiPolygon([laut]) if laut.geom_type == "Polygon" else laut
        wfeats.append(_feature(laut_geom, {"wilayah": "Laut/Lepas Pantai"}))
    with (DATA_DIR / "wilayah.geojson").open("w", encoding="utf-8") as f:
        json.dump(_fc(wfeats), f, ensure_ascii=False)

    # pesisir.geojson = buffer garis pantai (~5 km)
    coastline_band = coastal.difference(daratan.buffer(-0.03)).difference(
        daratan.buffer(-1.8)
    )
    if not coastline_band.is_empty:
        cg = MultiPolygon([coastline_band]) if coastline_band.geom_type == "Polygon" else coastline_band
        with (DATA_DIR / "pesisir.geojson").open("w", encoding="utf-8") as f:
            json.dump(_fc([_feature(cg, {"nama": "Pesisir Indonesia", "buffer_km": 5})]),
                      f, ensure_ascii=False)

    # zona_tsunami.geojson = pesisir dengan tingkat tinggi (contoh, basis buffer)
    tz = daratan.buffer(0.9, join_style="round").difference(daratan.buffer(-0.2))
    tz_feats = []
    if not tz.is_empty:
        tzg = MultiPolygon([tz]) if tz.geom_type == "Polygon" else tz
        tz_feats.append(_feature(tzg, {"nama": "Zona Tsunami (estimasi)", "tingkat": "tinggi"}))
    with (DATA_DIR / "zona_tsunami.geojson").open("w", encoding="utf-8") as f:
        json.dump(_fc(tz_feats), f, ensure_ascii=False)

    # zona_rawan_gempa.geojson = buffer di sekitar batas lempeng utama (contoh: seluruh daratan)
    zr = daratan.buffer(0.5)
    zrg = MultiPolygon([zr]) if zr.geom_type == "Polygon" else zr
    with (DATA_DIR / "zona_rawan_gempa.geojson").open("w", encoding="utf-8") as f:
        json.dump(_fc([_feature(zrg, {"nama": "Zona Rawan Gempa (estimasi)", "tingkat": "sedang"})]),
                  f, ensure_ascii=False)

    # titik_aman.geojson = contoh titik aman (placeholder)
    contoh_titik = [
        {"nama": "Titik Kumpul Banda Aceh", "jenis": "titik_kumpul", "lat": 5.55, "lon": 95.32},
        {"nama": "Shelter Bukit Tinggi", "jenis": "shelter", "lat": -0.94, "lon": 100.36},
        {"nama": "RS Dr. Cipto", "jenis": "rumah_sakit", "lat": -6.20, "lon": 106.85},
        {"nama": "Titik Kumpul Padang", "jenis": "titik_kumpul", "lat": -0.95, "lon": 100.35},
        {"nama": "Tanah Tinggi Palu", "jenis": "tanah_tinggi", "lat": -0.90, "lon": 119.85},
        {"nama": "Shelter Mataram", "jenis": "shelter", "lat": -8.59, "lon": 116.12},
        {"nama": "Titik Kumpul Ambon", "jenis": "titik_kumpul", "lat": -3.70, "lon": 128.18},
        {"nama": "Shelter Jayapura", "jenis": "shelter", "lat": -2.53, "lon": 140.72},
    ]
    pt_feats = [
        {
            "type": "Feature",
            "properties": {"nama": t["nama"], "jenis": t["jenis"], "sumber": "contoh"},
            "geometry": {"type": "Point", "coordinates": [t["lon"], t["lat"]]},
        }
        for t in contoh_titik
    ]
    with (DATA_DIR / "titik_aman.geojson").open("w", encoding="utf-8") as f:
        json.dump(_fc(pt_feats), f, ensure_ascii=False)

    print(f"GeoJSON ditulis ke {DATA_DIR}")


if __name__ == "__main__":
    build()
