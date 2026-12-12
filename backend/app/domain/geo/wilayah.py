"""Klasifikasi wilayah Indonesia dari koordinat / teks lokasi."""

from __future__ import annotations

import json
from functools import lru_cache

from shapely.geometry import Point, shape
from shapely.prepared import prep

from app.config.settings import get_settings

WILAYAH_LAUT = "Laut/Lepas Pantai"


@lru_cache
def _wilayah_regions() -> list[tuple[str, object, tuple]]:
    """Daftar (nama, prepared_geom, bounds) dari wilayah.geojson (kecuali laut)."""
    path = get_settings().geo_dir / "wilayah.geojson"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    regions: list[tuple[str, object, tuple]] = []
    for feat in data.get("features", []):
        props = feat.get("properties") or {}
        nama = props.get("wilayah")
        geom_json = feat.get("geometry")
        if not nama or not geom_json or nama == WILAYAH_LAUT:
            continue
        geom = shape(geom_json)
        regions.append((nama, prep(geom), geom.bounds))
    return regions


# Kata kunci nama wilayah (untuk klasifikasi teks cadangan)
TEXT_KEYWORDS: dict[str, list[str]] = {
    "Sumatra": [
        "sumatra", "sumatera", "aceh", "medan", "padang", "bengkulu", "lampung",
        "jambi", "palembang", "nias", "mentawai", "sinabung", "kerinci",
    ],
    "Jawa": [
        "jawa", "java", "jakarta", "bandung", "surabaya", "yogyakarta", "yogya",
        "semarang", "malang", "banyuwangi", "cilacap", "kebumen", "garut",
    ],
    "Kalimantan": ["kalimantan", "borneo", "pontianak", "banjarmasin", "samarinda", "balikpapan"],
    "Sulawesi": ["sulawesi", "makassar", "manado", "palu", "kendari", "gorontalo", "poso"],
    "Bali-Nusa Tenggara": [
        "bali", "lombok", "mataram", "nusa tenggara", "flores", "sumbawa",
        "sumba", "kupang", "timor", "ntb", "ntt", "denpasar",
    ],
    "Maluku": ["maluku", "ambon", "ternate", "ternate", "buru", "seram", "halmahera"],
    "Papua": ["papua", "jayapura", "biak", "nabire", "merauke", "sorong", "timika", "wamena"],
}


def classify_from_point(lon: float, lat: float) -> str:
    """Tentukan wilayah dari koordinat via poligon."""
    pt = Point(lon, lat)
    for nama, prepared, bounds in _wilayah_regions():
        minx, miny, maxx, maxy = bounds
        if not (minx <= lon <= maxx and miny <= lat <= maxy):
            continue
        if prepared.contains(pt) or prepared.covers(pt):
            return nama
    return WILAYAH_LAUT


def classify_from_text(lokasi: str | None) -> str | None:
    """Tebak wilayah dari nama tempat (fallback)."""
    if not lokasi:
        return None
    lower = lokasi.lower()
    for wilayah, keywords in TEXT_KEYWORDS.items():
        if any(k in lower for k in keywords):
            return wilayah
    if any(w in lower for w in ("laut", "sea", "offshore", "lepas pantai", "selat", "strait")):
        return WILAYAH_LAUT
    return None


def classify(lon: float, lat: float, lokasi: str | None = None) -> str:
    """Klasifikasi wilayah gabungan (poligon dulu, lalu teks)."""
    wilayah = classify_from_point(lon, lat)
    if wilayah != WILAYAH_LAUT:
        return wilayah
    text_w = classify_from_text(lokasi)
    return text_w or WILAYAH_LAUT
