"""One-off fast backfill of MAGMA VAR (volcano report) history.

The lifespan worker fetches one VAR page per minute (~10 days for the full
history). This runs the same `volcano_batch` step at a fixed rate under the
same worker lock and progress key, so it can stop and resume at any time and
the worker simply continues from wherever it left off.

Usage (from backend/):
    python -m app.cli.magma_var_backfill --rate 1
"""
from __future__ import annotations

import argparse
import asyncio
import time
from datetime import datetime

from app.domain.geohazard.magma_store import WIB
from app.domain.geohazard.magma_sync import volcano_batch
from app.domain.geohazard.service import FeedError

_TRANSIENT = ("error", "failures", "next_run")


async def backfill_var(service, rate: float = 1.0, max_failures: int = 12, log=print) -> bool:
    """Fetch VAR history pages until complete. True when complete, False when giving up."""
    store = service.magma_store
    spec = service.spec("volcano")
    feed = service.disk_key("magma:volcano")
    key = feed + ":history"
    failures = pages = rows_total = 0
    started = time.time()
    while True:
        wait = 1.0 / rate
        with store.worker() as acquired:
            if not acquired:  # the app worker is mid-run; try again shortly
                result = None
            else:
                heads = store.state(feed).get("data")
                if not heads:
                    log("volcano list not synced yet; waiting 60 s")
                    result, wait = None, 60.0
                else:
                    state = {k: v for k, v in store.state(key).items() if k not in _TRANSIENT}
                    try:
                        result, rows = await volcano_batch(service, spec, state, datetime.now(WIB).date(), heads)
                    except FeedError as exc:
                        failures += 1
                        wait = min(600.0, 10.0 * 2 ** (failures - 1)) if exc.status != 429 else max(60.0, exc.retry_after or 0)
                        log(f"error {exc.state}: {exc.message} (failure {failures}/{max_failures}, retry in {wait:.0f} s)")
                        if failures >= max_failures:
                            return False
                        result = None
                    else:
                        failures = 0
                        store.save(key, result, feed, rows)
                        pages += 1
                        rows_total += len(rows)
        if result is not None:
            progress = result.get("volcanoes", {})
            done = sum(1 for item in progress.values() if item.get("through"))
            if pages % 50 == 0 or result.get("complete"):
                rate_now = pages / max(1.0, time.time() - started)
                log(f"pages {pages}, reports {rows_total}, volcanoes done {done}/{len(heads)}, "
                    f"{rate_now:.2f} pages/s, at {result.get('last_code')}")
            if result.get("complete"):
                return True
        await asyncio.sleep(wait)


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill riwayat VAR MAGMA")
    parser.add_argument("--rate", type=float, default=1.0, help="halaman per detik (default 1)")
    args = parser.parse_args()
    from app.api.v1.public.geohazard import service

    def log(message: str) -> None:
        print(datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S"), message, flush=True)

    svc = service()
    svc.upstream_timeout = 30.0  # deep VAR pages can exceed the app's 8 s when MAGMA is busy
    ok = asyncio.run(backfill_var(svc, rate=args.rate, log=log))
    log("SELESAI: riwayat VAR lengkap" if ok else "BERHENTI: terlalu banyak kegagalan berturut-turut")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
