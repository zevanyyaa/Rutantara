"""Parser pesan EMSC WebSocket (standing_order).

Pesan JSON: {"action": "create"|"update", "data": {"geometry": {...}, "properties": {...}}}
"""

from __future__ import annotations

import json

from app.config.logging_conf import get_logger
from app.ingestion.normalize import RawEvent
from app.utils.timeutil import ensure_utc, parse_fdsn_time

log = get_logger(__name__)


def parse_emsc_ws_message(message: str) -> list[RawEvent]:
    """Parse satu pesan WS EMSC menjadi RawEvent."""
    try:
        payload = json.loads(message)
    except (TypeError, ValueError):
        return []
    action = payload.get("action")
    if action not in ("create", "update"):
        return []
    data = payload.get("data") or payload
    try:
        return [_event_from_data(data)]
    except Exception as exc:  # noqa: BLE001
        log.warning("emsc_ws_parse_error", error=str(exc))
        return []


def _event_from_data(data: dict) -> RawEvent:
    geom = data.get("geometry") or {}
    coords = geom.get("coordinates") or []
    props = data.get("properties") or {}

    lon = float(coords[0]) if len(coords) > 0 else float(props.get("lon"))
    lat = float(coords[1]) if len(coords) > 1 else float(props.get("lat"))
    depth = float(coords[2]) if len(coords) > 2 else props.get("depth")

    time_raw = props.get("time") or props.get("lastupdate")
    waktu = ensure_utc(parse_fdsn_time(time_raw))
    mag = float(props.get("mag"))
    magtype = props.get("magtype")
    region = props.get("flynn_region") or props.get("region")

    return RawEvent(
        sumber="EMSC",
        waktu_utc=waktu,  # type: ignore[arg-type]
        lat=lat,
        lon=lon,
        magnitudo=mag,
        kedalaman_km=float(depth) if depth is not None else None,
        sumber_event_id=props.get("unid") or props.get("source_id"),
        tipe_mag=magtype,
        agensi="EMSC",
        lokasi=region,
        meta={"lastupdate": props.get("lastupdate"), "auth": props.get("auth")},
    )
