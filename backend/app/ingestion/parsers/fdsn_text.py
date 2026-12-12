"""Parser respons FDSN format=text (ISC/USGS/EMSC).

Format: kolom dipisah "|", header diawali "#".
EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName
"""

from __future__ import annotations

from app.config.logging_conf import get_logger
from app.ingestion.normalize import RawEvent
from app.utils.timeutil import parse_fdsn_time

log = get_logger(__name__)

FDSN_COLUMNS = [
    "event_id",
    "time",
    "latitude",
    "longitude",
    "depth",
    "author",
    "catalog",
    "contributor",
    "contributor_id",
    "mag_type",
    "magnitude",
    "mag_author",
    "event_location_name",
]


def is_empty_response(body: str) -> bool:
    """Data kosong jika tidak ada baris data (selain komentar '#') atau body kosong."""
    if not body or not body.strip():
        return True
    has_data = any(
        line.strip() and not line.strip().startswith("#") for line in body.splitlines()
    )
    return not has_data


def parse_fdsn_text(body: str, sumber: str, realtime: bool = False) -> list[RawEvent]:
    """Parse teks FDSN menjadi daftar RawEvent."""
    if is_empty_response(body):
        return []
    events: list[RawEvent] = []
    lines: list[str] = []
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        lines.append(line)

    for line in lines:
        parts = line.split("|")
        if len(parts) < len(FDSN_COLUMNS):
            parts += [""] * (len(FDSN_COLUMNS) - len(parts))
        row = dict(zip(FDSN_COLUMNS, parts, strict=False))
        try:
            raw = _row_to_event(row, sumber, realtime)
            if raw is not None:
                events.append(raw)
        except Exception as exc:  # noqa: BLE001
            log.warning("fdsn_parse_row_error", sumber=sumber, error=str(exc))
    return events


def _row_to_event(row: dict[str, str], sumber: str, realtime: bool) -> RawEvent | None:
    try:
        waktu = parse_fdsn_time(row["time"])
    except (ValueError, KeyError):
        return None
    try:
        lat = float(row["latitude"])
        lon = float(row["longitude"])
    except (ValueError, KeyError):
        return None
    try:
        mag = float(row["magnitude"])
    except (ValueError, KeyError):
        return None

    depth: float | None
    try:
        depth = float(row["depth"]) if row.get("depth") else None
    except ValueError:
        depth = None

    agensi = row.get("author") or row.get("contributor") or sumber
    event_id = row.get("event_id") or f"{sumber}-{row['time']}-{lat}-{lon}"

    return RawEvent(
        sumber=sumber,
        waktu_utc=waktu,
        lat=lat,
        lon=lon,
        magnitudo=mag,
        kedalaman_km=depth,
        sumber_event_id=event_id,
        tipe_mag=row.get("mag_type") or None,
        agensi=agensi or None,
        lokasi=row.get("event_location_name") or None,
        meta={
            "catalog": row.get("catalog"),
            "contributor": row.get("contributor"),
            "contributor_id": row.get("contributor_id"),
            "mag_author": row.get("mag_author"),
        },
    )
