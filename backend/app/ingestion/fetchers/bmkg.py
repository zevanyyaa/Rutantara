"""Fetcher BMKG (autogempa/terkini/dirasakan)."""

from __future__ import annotations

import asyncio

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.ingestion.fetchers.base import BaseFetcher
from app.ingestion.normalize import RawEvent
from app.ingestion.parsers.bmkg_json import parse_bmkg_json

log = get_logger(__name__)


class BMKGFetcher(BaseFetcher):
    sumber = "BMKG"
    realtime = True

    def __init__(self, client=None) -> None:
        super().__init__(client)
        self._s = get_settings()

    async def fetch_realtime(self) -> list[RawEvent]:
        """Ambil ketiga endpoint sekaligus, gabung, dedup internal by sumber_event_id."""
        results = await asyncio.gather(
            self._fetch_json(self._s.bmkg_autogempa_url),
            self._fetch_json(self._s.bmkg_terkini_url),
            self._fetch_json(self._s.bmkg_dirasakan_url),
            return_exceptions=True,
        )
        seen: set[str] = set()
        events: list[RawEvent] = []
        for res in results:
            if isinstance(res, Exception):
                log.warning("bmkg_fetch_error", error=str(res))
                continue
            for ev in res:
                key = ev.sumber_event_id or f"{ev.lat}-{ev.lon}-{ev.magnitudo}"
                if key in seen:
                    continue
                seen.add(key)
                events.append(ev)
        return events

    async def _fetch_json(self, url: str) -> list[RawEvent]:
        resp = await self._request(url, timeout=20)
        if resp is None or resp.status_code != 200:
            return []
        try:
            payload = resp.json()
        except ValueError:
            log.warning("bmkg_json_invalid", url=url)
            return []
        return parse_bmkg_json(payload)

    async def fetch(self, start=None, end=None) -> list[RawEvent]:  # type: ignore[override]
        return await self.fetch_realtime()
