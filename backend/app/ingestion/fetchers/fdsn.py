"""Fetcher FDSN generik (ISC/USGS/EMSC) dengan pemecahan jendela rekursif."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.ingestion.fetchers.base import BaseFetcher
from app.ingestion.normalize import RawEvent
from app.ingestion.parsers.fdsn_text import parse_fdsn_text
from app.utils.timeutil import to_fdsn_str

log = get_logger(__name__)


class FDSNFetcher(BaseFetcher):
    """Fetcher katalog FDSN. Subclass menetapkan `sumber` & `url`."""

    def __init__(self, client=None) -> None:
        super().__init__(client)
        self._s = get_settings()

    def _params(self, start: datetime, end: datetime) -> dict:
        params = {
            "format": "text",
            "starttime": to_fdsn_str(start),
            "endtime": to_fdsn_str(end),
            "minlatitude": self._s.idn_min_lat,
            "maxlatitude": self._s.idn_max_lat,
            "minlongitude": self._s.idn_min_lon,
            "maxlongitude": self._s.idn_max_lon,
        }
        # ISC: JANGAN kirim limit. USGS & EMSC: limit=20000.
        if self.sumber != "ISC":
            params["limit"] = self._s.fdsn_request_limit
        return params

    async def fetch(self, start: datetime, end: datetime) -> list[RawEvent]:
        return await self._fetch_window(start, end)

    async def _fetch_window(self, start: datetime, end: datetime) -> list[RawEvent]:
        resp = await self._request(self.url, self._params(start, end))
        if resp is None:
            # gagal total untuk jendela ini -> pecah bila masih besar
            if (end - start) > timedelta(hours=self._s.fdsn_split_window_hours):
                log.info("fdsn_split_after_error", sumber=self.sumber)
                return await self._split(start, end)
            log.error("fdsn_gagal_minimum", sumber=self.sumber)
            return []

        if resp.status_code == 204:
            return []

        body = resp.text
        line_count = sum(1 for ln in body.splitlines() if ln.strip() and not ln.startswith("#"))

        # Hasil mencapai limit & jendela > 6 jam -> pecah dua rekursif
        if (
            line_count >= self._s.fdsn_request_limit
            and (end - start) > timedelta(hours=self._s.fdsn_split_window_hours)
        ):
            log.info(
                "fdsn_window_penuh",
                sumber=self.sumber,
                lines=line_count,
                start=to_fdsn_str(start),
                end=to_fdsn_str(end),
            )
            return await self._split(start, end)

        await asyncio.sleep(self._s.fdsn_request_delay)
        return parse_fdsn_text(body, self.sumber, self.realtime)

    async def _split(self, start: datetime, end: datetime) -> list[RawEvent]:
        mid = start + (end - start) / 2
        left, right = await asyncio.gather(
            self._fetch_window(start, mid),
            self._fetch_window(mid, end),
        )
        return left + right


class ISCFetcher(FDSNFetcher):
    sumber = "ISC"
    realtime = False

    def __init__(self, client=None) -> None:
        super().__init__(client)
        self.url = self._s.isc_url


class USGSFetcher(FDSNFetcher):
    sumber = "USGS"
    realtime = False

    def __init__(self, client=None) -> None:
        super().__init__(client)
        self.url = self._s.usgs_url


class EMSCFetcher(FDSNFetcher):
    sumber = "EMSC"
    realtime = False

    def __init__(self, client=None) -> None:
        super().__init__(client)
        self.url = self._s.emsc_url
