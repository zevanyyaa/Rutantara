"""Filter wilayah Indonesia: poligon + kata kunci teks."""

from __future__ import annotations

from app.config.constants import FOREIGN_LOCATION_KEYWORDS
from app.config.logging_conf import get_logger
from app.domain.geo.polygon import inside_indonesia
from app.domain.geo.wilayah import classify
from app.ingestion.normalize import RawEvent

log = get_logger(__name__)


def text_mentions_indonesia(lokasi: str | None) -> bool:
    if not lokasi:
        return False
    return "indonesia" in lokasi.lower()


def text_mentions_foreign(lokasi: str | None) -> bool:
    if not lokasi:
        return False
    lower = lokasi.lower()
    return any(kw.lower() in lower for kw in FOREIGN_LOCATION_KEYWORDS)


def passes_geo_filter(event: RawEvent) -> bool:
    """Lolos jika di dalam poligon Indonesia ATAU teks menyebut Indonesia.

    Aturan:
    - Di dalam poligon -> pertahankan (kecuali teks jelas menyebut negara lain
      DAN tidak menyebut Indonesia).
    - Di luar poligon: hanya pertahankan bila lokasi menyebut 'Indonesia' dan
      tidak menyebut negara lain.
    """
    in_poly = inside_indonesia(event.lon, event.lat)
    mentions_id = text_mentions_indonesia(event.lokasi)
    mentions_foreign = text_mentions_foreign(event.lokasi)

    if in_poly:
        if mentions_foreign and not mentions_id:
            return False
        return True

    # di luar poligon
    return mentions_id and not mentions_foreign


def filter_events(events: list[RawEvent]) -> list[RawEvent]:
    kept: list[RawEvent] = []
    dropped = 0
    for ev in events:
        if passes_geo_filter(ev):
            kept.append(ev)
        else:
            dropped += 1
    if dropped:
        log.info("geo_filter_dropped", jumlah=dropped, total=len(events))
    return kept


def classify_wilayah(event: RawEvent) -> str:
    return classify(event.lon, event.lat, event.lokasi)
