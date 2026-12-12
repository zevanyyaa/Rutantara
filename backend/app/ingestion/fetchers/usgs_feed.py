"""Fetcher USGS GeoJSON feed (cadangan realtime)."""

from __future__ import annotations

from datetime import datetime

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.ingestion.fetchers.base import BaseFetcher
from app.ingestion.normalize import RawEvent
from app.utils.timeutil import ensure_utc

log = get_logger(__name__)


class USGSFeedFetcher(BaseFetcher):
    sumber = "USGS"
    realtime = True

    def __init__(self, client=None) -> None:
        super().__init__(client)
        self._s = get_settings()

    async def fetch_realtime(self) -> list[RawEvent]:
        resp = await self._request(self._s.usgs_feed_url, timeout=30)
        if resp is None or resp.status_code != 200:
            return []
        try:
            payload = resp.json()
        except ValueError:
            return []
        events: list[RawEvent] = []
        for feat in payload.get("features", []):
            ev = self._feature_to_event(feat)
            if ev is not None:
                events.append(ev)
        return events

    def _feature_to_event(self, feat: dict) -> RawEvent | None:
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        props = feat.get("properties") or {}
        if len(coords) < 2:
            return None
        lon, lat = float(coords[0]), float(coords[1])
        depth = float(coords[2]) if len(coords) > 2 else None
        mag = props.get("mag")
        if mag is None:
            return None
        ts = props.get("time")
        if ts is None:
            return None
        waktu = ensure_utc(datetime.fromtimestamp(int(ts) / 1000))
        return RawEvent(
            sumber="USGS",
            waktu_utc=waktu,  # type: ignore[arg-type]
            lat=lat,
            lon=lon,
            magnitudo=float(mag),
            kedalaman_km=depth,
            sumber_event_id=feat.get("id") or props.get("code"),
            tipe_mag=props.get("magType"),
            agensi="USGS",
            lokasi=props.get("place"),
            meta={"status": props.get("status"), "url": props.get("url")},
        )

    async def fetch(self, start=None, end=None) -> list[RawEvent]:  # type: ignore[override]
        return await self.fetch_realtime()
