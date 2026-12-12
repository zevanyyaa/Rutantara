"""Perencanaan jendela backfill."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Window:
    start: datetime
    end: datetime

    @property
    def label(self) -> str:
        return f"{self.start.date()}_{self.end.date()}"


def plan_windows(
    start: datetime,
    end: datetime,
    chunk_days: int = 30,
) -> list[Window]:
    """Bagi rentang waktu besar menjadi jendela per chunk_days.

    Budget waktu: jendela kecil mempermudah resume & retry. FDSN splitting
    rekursif tetap dipakai di dalam tiap jendela bila penuh.
    """
    if start >= end:
        return []
    windows: list[Window] = []
    cursor = start
    step = timedelta(days=chunk_days)
    while cursor < end:
        w_end = min(cursor + step, end)
        windows.append(Window(start=cursor, end=w_end))
        cursor = w_end
    return windows


def default_start_year() -> int:
    """ISC memiliki arsip hingga awal 1900-an. Mulai dari 1900."""
    return 1900
