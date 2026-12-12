"""Deduplikasi lintas sumber.

Dua event dianggap sama jika selisih waktu <= 15 detik dan selisih lat/lon
<= 0.5 derajat. Prioritas historis: ISC > USGS > EMSC. Prioritas realtime:
BMKG > EMSC > USGS. Event prioritas lebih tinggi menggantikan yang lebih rendah.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config.constants import Sumber
from app.config.settings import get_settings
from app.ingestion.normalize import NormalizedEvent


@dataclass
class DedupResult:
    kanonik: list[NormalizedEvent]
    # pemetaan id event non-kanonik -> id kanonik (diisi oleh pipeline jika ada id)
    pengganti: dict[int, int]


def _is_duplicate(a: NormalizedEvent, b: NormalizedEvent, time_tol: float, coord_tol: float) -> bool:
    dt = abs((a.waktu_utc - b.waktu_utc).total_seconds())
    if dt > time_tol:
        return False
    if abs(a.lat - b.lat) > coord_tol:
        return False
    if abs(a.lon - b.lon) > coord_tol:
        return False
    return True


def _priority(ev: NormalizedEvent) -> int:
    return Sumber.priority(ev.sumber, ev.is_realtime)


def dedup_events(events: list[NormalizedEvent]) -> DedupResult:
    """Gabungkan event duplikat, pertahankan sumber prioritas tertinggi.

    Mengembalikan daftar kanonik dan peta indeks input -> indeks kanonik.
    """
    settings = get_settings()
    time_tol = settings.dedup_time_tolerance_seconds
    coord_tol = settings.dedup_coord_tolerance_deg

    kanonik: list[NormalizedEvent] = []
    index_map: dict[int, int] = {}

    for idx, ev in enumerate(events):
        matched_k = -1
        for kidx, k in enumerate(kanonik):
            if _is_duplicate(ev, k, time_tol, coord_tol):
                matched_k = kidx
                break
        if matched_k == -1:
            kanonik.append(ev)
            index_map[idx] = len(kanonik) - 1
        else:
            existing = kanonik[matched_k]
            if _priority(ev) < _priority(existing):
                # sumber baru lebih tinggi -> gantikan, simpan relasi sumber
                ev.meta.setdefault("sumber_terkait", [])
                ev.meta["sumber_terkait"].append(existing.sumber)
                ev.meta["sumber_terkait"].extend(existing.meta.get("sumber_terkait", []))
                kanonik[matched_k] = ev
            else:
                existing.meta.setdefault("sumber_terkait", [])
                existing.meta["sumber_terkait"].append(ev.sumber)
                existing.meta["sumber_terkait"].extend(ev.meta.get("sumber_terkait", []))
            index_map[idx] = matched_k

    return DedupResult(kanonik=kanonik, pengganti=index_map)


def is_same_event(a: NormalizedEvent, b: NormalizedEvent) -> bool:
    """Dipakai repository untuk cek duplikat terhadap DB (real-time update)."""
    settings = get_settings()
    return _is_duplicate(
        a,
        b,
        settings.dedup_time_tolerance_seconds,
        settings.dedup_coord_tolerance_deg,
    )
