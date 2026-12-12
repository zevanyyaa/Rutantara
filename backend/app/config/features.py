"""Flag fitur sederhana berbasis env."""

from __future__ import annotations

from dataclasses import dataclass

from app.config.settings import get_settings


@dataclass(frozen=True)
class Features:
    isc: bool
    usgs: bool
    emsc: bool
    emsc_ws: bool
    bmkg: bool
    realtime_fdsn: bool
    osrm: bool
    web_push: bool
    email: bool
    metrics: bool
    live_location: bool


def load_features() -> Features:
    s = get_settings()
    return Features(
        isc=s.isc_enabled,
        usgs=s.usgs_enabled,
        emsc=s.emsc_enabled,
        emsc_ws=s.emsc_ws_enabled,
        bmkg=s.bmkg_enabled,
        realtime_fdsn=s.realtime_fdsn_enabled,
        osrm=s.osrm_enabled,
        web_push=bool(s.vapid_public_key and s.vapid_private_key),
        email=bool(s.smtp_host),
        metrics=s.metrics_enabled,
        live_location=True,
    )


def get_features() -> Features:
    return load_features()
