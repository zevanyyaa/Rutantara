"""Generator CSV streaming untuk ekspor gempa."""

from __future__ import annotations

import csv
import io
from collections.abc import AsyncIterator
from datetime import datetime, timezone

CSV_HEADER = [
    "id",
    "sumber",
    "waktu_utc",
    "lat",
    "lon",
    "kedalaman_km",
    "magnitudo",
    "tipe_mag",
    "agensi",
    "lokasi",
    "wilayah",
    "potensi_tsunami",
    "dirasakan",
]


def _safe_text(value: object) -> str:
    """Protect spreadsheet viewers without changing numeric coordinate columns."""
    s = str(value or "")
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) or s.startswith(("\t", "\r", "\n")) else s


def _row(gempa: object) -> list[str]:
    g = gempa
    return [
        _safe_text(getattr(g, "id", "")),
        _safe_text(getattr(g, "sumber", "")),
        _fmt(getattr(g, "waktu_utc", None)),
        str(getattr(g, "lat", "")),
        str(getattr(g, "lon", "")),
        str(getattr(g, "kedalaman_km", "") if getattr(g, "kedalaman_km", None) is not None else ""),
        str(getattr(g, "magnitudo", "")),
        _safe_text(getattr(g, "tipe_mag", "")),
        _safe_text(getattr(g, "agensi", "")),
        _safe_text(getattr(g, "lokasi", "")),
        _safe_text(getattr(g, "wilayah", "")),
        _safe_text(getattr(g, "potensi_tsunami", "")),
        _safe_text(getattr(g, "dirasakan", "")),
    ]


def _fmt(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)).isoformat()


async def stream_csv(gempa_iter: AsyncIterator[object]) -> AsyncIterator[str]:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    yield buffer.getvalue()
    buffer.seek(0)
    buffer.truncate(0)
    async for g in gempa_iter:
        writer.writerow(_row(g))
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
