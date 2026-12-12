"""Test filter poligon & teks Indonesia."""

from __future__ import annotations

from datetime import UTC, datetime

from app.ingestion.geo_filter import passes_geo_filter
from app.ingestion.normalize import RawEvent


def _ev(lat, lon, lokasi):
    return RawEvent(
        sumber="USGS", waktu_utc=datetime(2024, 1, 1, tzinfo=UTC),
        lat=lat, lon=lon, magnitudo=5.0, lokasi=lokasi,
    )


def test_inside_indonesia_kept():
    assert passes_geo_filter(_ev(-6.2, 106.8, "Java, Indonesia")) is True
    assert passes_geo_filter(_ev(5.55, 95.32, "Banda Aceh")) is True


def test_foreign_excluded():
    assert passes_geo_filter(_ev(3.14, 101.69, "Kuala Lumpur, Malaysia")) is False
    assert passes_geo_filter(_ev(1.35, 103.82, "Singapore")) is False
    assert passes_geo_filter(_ev(-6.0, 142.0, "Papua New Guinea")) is False


def test_offshore_outside_polygon_with_indonesia_text_kept():
    # Jauh di laut tapi teks menyebut Indonesia
    assert passes_geo_filter(_ev(-12.5, 118.0, "South of Indonesia")) is True


def test_foreign_text_inside_polygon_dropped():
    # Di dalam poligon tapi teks jelas negara lain tanpa Indonesia
    assert passes_geo_filter(_ev(1.4, 103.8, "Philippines trench")) is False
