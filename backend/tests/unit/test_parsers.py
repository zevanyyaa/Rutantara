"""Test parser FDSN & BMKG."""

from __future__ import annotations

from app.ingestion.parsers.bmkg_json import has_tsunami_potential, parse_bmkg_json
from app.ingestion.parsers.fdsn_text import is_empty_response, parse_fdsn_text

FDSN_BODY = (
    "# EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|"
    "ContributorID|MagType|Magnitude|MagAuthor|EventLocationName\n"
    "us1|2024-01-01T00:00:00|0.5|99.5|30|US|NEIC|US|1|ml|5.2|US|Mentawai, Indonesia\n"
    "us2|2024-01-02T03:04:05|-6.2|106.8|50|US|NEIC|US|2|mb|4.9|US|Java, Indonesia\n"
)


def test_parse_fdsn_basic():
    events = parse_fdsn_text(FDSN_BODY, "USGS")
    assert len(events) == 2
    ev = events[0]
    assert ev.magnitudo == 5.2
    assert ev.lat == 0.5
    assert ev.lon == 99.5
    assert ev.kedalaman_km == 30
    assert "Mentawai" in ev.lokasi


def test_parse_fdsn_empty():
    assert is_empty_response("") is True
    assert is_empty_response("# EventID|Time\n") is True
    assert parse_fdsn_text("", "USGS") == []


def test_bmkg_autogempa():
    payload = {
        "Infogempa": {
            "gempa": {
                "DateTime": "2024-03-14 07:10:00",
                "Coordinates": "-1.20,100.50",
                "Magnitude": "5.6",
                "Kedalaman": "30 km",
                "Wilayah": "Pesisir Barat Sumatera",
                "Potensi": "Tidak berpotensi tsunami",
                "Dirasakan": "II Padang",
            }
        }
    }
    events = parse_bmkg_json(payload)
    assert len(events) == 1
    ev = events[0]
    assert ev.sumber == "BMKG"
    assert ev.magnitudo == 5.6
    assert ev.lat == -1.20
    assert ev.dirasakan == "II Padang"


def test_bmkg_coordinates_south():
    payload = {
        "Infogempa": {
            "gempa": {
                "DateTime": "2024-03-14 07:10:00",
                "Coordinates": "6.90 S,110.50 E",
                "Magnitude": "5.0",
                "Kedalaman": "10 km",
                "Wilayah": "Jawa Tengah",
            }
        }
    }
    ev = parse_bmkg_json(payload)[0]
    assert ev.lat == -6.90
    assert ev.lon == 110.50


def test_tsunami_potential_interpretation():
    assert has_tsunami_potential("Berpotensi tsunami") is True
    assert has_tsunami_potential("Tidak berpotensi tsunami") is False
    assert has_tsunami_potential(None) is False
