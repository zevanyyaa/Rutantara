"""Parser respons BMKG (autogempa/terkini/dirasakan JSON).

Field penting: DateTime, Coordinates, Lintang, Bujur, Magnitude, Kedalaman,
Wilayah, Potensi (tsunami), Dirasakan, Shakemap.
"""

from __future__ import annotations

import re

from app.config.logging_conf import get_logger
from app.ingestion.normalize import RawEvent
from app.utils.timeutil import parse_bmkg_datetime

log = get_logger(__name__)


def _parse_number(text: str | None) -> float | None:
    if text is None:
        return None
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(text))
    if not match:
        return None
    return float(match.group(0).replace(",", "."))


def _parse_coordinates(coords: str | None) -> tuple[float | None, float | None]:
    """Format BMKG: '5.55 N,95.32 E' / '6.90 S,110.50 E'."""
    if not coords:
        return None, None
    try:
        lat_raw, lon_raw = [c.strip() for c in coords.split(",")]
    except ValueError:
        return None, None

    def parse_one(s: str) -> float | None:
        s = s.strip().upper()
        num = _parse_number(s)
        if num is None:
            return None
        # Petunjuk arah: S/LS/BB = negatif (selatan/barat)
        if any(tok in s for tok in ("LS", "BB", "S", "W")):
            return -abs(num)
        # Sudah bertanda negatif (mis. "-1.20")
        if num < 0:
            return num
        return abs(num)

    return parse_one(lat_raw), parse_one(lon_raw)


def _extract_records(payload: dict) -> list[dict]:
    """Ambil daftar gempa dari berbagai bentuk respons BMKG."""
    data = payload.get("Infogempa") or payload.get("data") or payload
    if isinstance(data, dict):
        gempa = data.get("gempa")
        if isinstance(gempa, list):
            return gempa
        if isinstance(gempa, dict):
            return [gempa]
        # autogempa: objek langsung di bawah Infogempa
        if "DateTime" in data or "Wilayah" in data:
            return [data]
    return []


def parse_bmkg_json(payload: dict) -> list[RawEvent]:
    events: list[RawEvent] = []
    for rec in _extract_records(payload):
        try:
            event = _record_to_event(rec)
            if event is not None:
                events.append(event)
        except Exception as exc:  # noqa: BLE001
            log.warning("bmkg_parse_error", error=str(exc))
    return events


def _record_to_event(rec: dict) -> RawEvent | None:
    dt_raw = rec.get("DateTime")
    if not dt_raw:
        return None
    try:
        waktu = parse_bmkg_datetime(dt_raw)
    except ValueError:
        return None

    lat, lon = _parse_coordinates(rec.get("Coordinates"))
    if lat is None or lon is None:
        lat = _parse_number(rec.get("Lintang"))
        lon = _parse_number(rec.get("Bujur"))
        lintang = (rec.get("Lintang") or "").upper()
        bujur = (rec.get("Bujur") or "").upper()
        if lat is not None and ("LS" in lintang or "S" in lintang):
            lat = -abs(lat)
        if lon is not None and ("BB" in bujur or "W" in bujur):
            lon = -abs(lon)
    if lat is None or lon is None:
        return None

    mag = _parse_number(rec.get("Magnitude"))
    if mag is None:
        return None
    depth = _parse_number(rec.get("Kedalaman"))

    potensi = rec.get("Potensi")
    event_key = f"BMKG-{waktu.isoformat()}"

    return RawEvent(
        sumber="BMKG",
        waktu_utc=waktu,
        lat=lat,
        lon=lon,
        magnitudo=mag,
        kedalaman_km=depth,
        sumber_event_id=event_key,
        tipe_mag="M",
        agensi="BMKG",
        lokasi=rec.get("Wilayah"),
        potensi_tsunami=potensi if potensi else None,
        dirasakan=rec.get("Dirasakan") or None,
        meta={"shakemap": rec.get("Shakemap")},
    )


def has_tsunami_potential(potensi: str | None) -> bool:
    """Interpretasi field Potensi BMKG: berpotensi tsunami atau tidak."""
    if not potensi:
        return False
    lower = potensi.lower()
    if "tidak" in lower or "tidak berpotensi" in lower:
        return False
    return "tsunami" in lower and "potensi" in lower or "berpotensi" in lower
