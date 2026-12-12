"""Base fetcher: HTTP async dengan retry & backoff."""

from __future__ import annotations

import asyncio
from datetime import datetime

import httpx

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.ingestion.normalize import RawEvent

log = get_logger(__name__)


class BaseFetcher:
    """Base kelas fetcher."""

    sumber: str = "BASE"
    realtime: bool = False

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client
        self._settings = get_settings()

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self._settings.fdsn_timeout),
                headers={"User-Agent": "Rutantara/1.0 (+https://rutantara.id)"},
            )
        return self._client

    async def _request(
        self,
        url: str,
        params: dict | None = None,
        timeout: float | None = None,
    ) -> httpx.Response | None:
        client = await self._get_client()
        backoff = self._settings.fdsn_backoff_list
        attempts = self._settings.fdsn_retry_attempts
        last_exc: Exception | None = None
        for i in range(attempts):
            try:
                resp = await client.get(
                    url,
                    params=params,
                    timeout=timeout or self._settings.fdsn_timeout,
                )
                if resp.status_code in (200, 204):
                    return resp
                # 4xx selain 429: tidak retry
                if 400 <= resp.status_code < 500 and resp.status_code != 429:
                    log.warning(
                        "fetch_client_error", sumber=self.sumber, status=resp.status_code
                    )
                    return resp
                log.warning(
                    "fetch_server_error", sumber=self.sumber, status=resp.status_code
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                log.warning("fetch_transport_error", sumber=self.sumber, error=str(exc))
            if i < len(backoff):
                await asyncio.sleep(backoff[i])
        if last_exc:
            log.error("fetch_gagal", sumber=self.sumber, error=str(last_exc))
        return None

    async def fetch(self, start: datetime, end: datetime) -> list[RawEvent]:  # pragma: no cover
        raise NotImplementedError

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
