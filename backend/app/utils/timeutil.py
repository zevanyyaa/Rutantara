"""Utilitas waktu (UTC, WIB/WITA/WIT, parsing)."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.config.constants import TZ_OPTIONS


def utcnow() -> datetime:
    return datetime.now(UTC)


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_fdsn_time(raw: str) -> datetime:
    """Parse format FDSN (YYYY-MM-DDTHH:MM:SS) atau ISO dengan milidetik."""
    raw = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        # fallback format tanpa T
        dt = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
    return ensure_utc(dt)  # type: ignore[return-value]


def parse_bmkg_datetime(raw: str) -> datetime:
    """BMKG DateTime ISO 8601 ber-offset UTC; dukung data lama WIB tanpa offset."""
    value = raw.strip()
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        if "T" in value:
            raise ValueError("BMKG ISO DateTime tanpa zona waktu")
        dt = dt.replace(tzinfo=ZoneInfo("Asia/Jakarta"))
    return dt.astimezone(UTC)


def to_tz(dt: datetime | None, tz_label: str = "WIB") -> datetime | None:
    if dt is None:
        return None
    dt = ensure_utc(dt)
    tzname = TZ_OPTIONS.get(tz_label.upper(), "Asia/Jakarta")
    return dt.astimezone(ZoneInfo(tzname))  # type: ignore[union-attr]


def format_waktu(dt: datetime | None, tz_label: str = "WIB") -> str:
    """Format tampilan: '12 Des 2026 14:03 WIB'."""
    if dt is None:
        return "-"
    local = to_tz(dt, tz_label)
    bulan = [
        "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
        "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
    ]
    assert local is not None
    return (
        f"{local.day} {bulan[local.month - 1]} {local.year} "
        f"{local.hour:02d}:{local.minute:02d} {tz_label.upper()}"
    )


def to_fdsn_str(dt: datetime) -> str:
    """Format untuk parameter FDSN: YYYY-MM-DDTHH:MM:SS."""
    return ensure_utc(dt).strftime("%Y-%m-%dT%H:%M:%S")  # type: ignore[union-attr]
