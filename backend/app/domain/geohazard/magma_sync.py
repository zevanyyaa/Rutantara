"""Scheduled ingestion of the documented MAGMA v2 feeds."""
import asyncio
import hashlib
import re
import time
from datetime import date, datetime, timedelta

from . import normalize as n
from .magma_store import WIB
from .service import DOMAINS, MAGMA_CATALOGS, FeedError

OVERLAP = timedelta(days=7)
YESTERDAY = timedelta(days=1)
VAR_START = date(2015, 5, 1)


def last_page(payload, page, *, flat=False):
    meta = payload if flat else n.at(payload, "meta")
    current, last = n.at(meta, "current_page"), n.at(meta, "last_page")
    # An empty window comes back as current_page 1, last_page 0: that is a complete, empty result.
    if type(current) is not int or type(last) is not int or current != page or last < 0:
        raise FeedError("invalid_response", "Metadata halaman MAGMA tidak sesuai dokumentasi.")
    return current >= last


async def catalog_batch(service, spec, name, mode, state, today):
    page = state.get("page", 1)
    history = mode == "history"
    if history:
        end = state.get("end") or (today - YESTERDAY).isoformat()
        params = {"end_date": end, "page": page}
    else:
        through = date.fromisoformat(state["through"]) if state.get("through") else today
        start = state.get("start") or (min(today, through) - OVERLAP).isoformat()
        end = state.get("end") or today.isoformat()
        params = {"start_date": start, "end_date": end, "page": page}
    payload = await service.magma_json(spec["path"] + "/filter", params)
    complete = last_page(payload, page)
    rows = n.mapped(payload, spec, name, require_id=True)
    saved = time.time()
    if history:
        return {"end": end, "page": page + 1, "complete": complete}, rows
    if complete:
        return {"saved": saved, "through": end, "next_run": saved + service.magma_interval(name, spec)}, rows
    return {"saved": saved, "through": state.get("through"), "start": start, "end": end, "page": page + 1}, rows


async def snapshot_batch(service, spec, name):
    catalog = name == "volcano" and spec["path"] == MAGMA_CATALOGS["volcano"]
    if catalog:
        spec = {**spec, "fields": {**spec["fields"], "notice_number": "laporan_terakhir.noticenumber"}}
    payload = await service.magma_json(spec["path"], spec.get("params") or {})
    if name == "summary" and spec.get("format") == "highlights":
        rows = n.magma_highlights(payload)
    else:
        rows = n.mapped(payload, spec, name, require_id=catalog)
    if name == "seismic":
        for row in rows:
            if row.get("image_url"):
                row["media_id"] = hashlib.sha256(row["image_url"].encode()).hexdigest()[:32]
    archive = [
        {**row, "id": row["id"] + ":" + row["notice_number"]}
        for row in rows if catalog and row.get("notice_number")
    ]
    saved = time.time()
    return {"data": rows, "saved": saved, "next_run": saved + service.magma_interval(name, spec)}, archive


async def volcano_batch(service, spec, state, today, heads):
    codes = {
        row["id"].removeprefix("magma:volcano:"): row["notice_number"]
        for row in heads if row.get("notice_number")
        and re.fullmatch(r"[A-Za-z0-9_-]{1,20}", row["id"].removeprefix("magma:volcano:"))
    }
    progress = state.get("volcanoes", {}).copy()
    pending = sorted(code for code in codes if progress.get(code, {}).get("head") != codes[code])
    if not pending:
        return {"volcanoes": progress, "last_code": state.get("last_code", ""),
                "complete": bool(codes), "next_run": time.time() + 900}, []

    code = next((code for code in pending if code > state.get("last_code", "")), pending[0])
    cursor = progress.get(code, {})
    page = cursor.get("page", 1)
    through = cursor.get("through")
    start = cursor.get("start") or (
        max(VAR_START, min(today, date.fromisoformat(through)) - OVERLAP) if through else VAR_START
    ).isoformat()
    end = cursor.get("end") or (today - YESTERDAY).isoformat()  # VAR filter rejects end_date >= today
    payload = await service.magma_json(spec["path"] + "/filter",
                                       {"code": code, "start_date": start, "end_date": end, "page": page})
    complete = last_page(payload, page, flat=True)
    mapping = {**spec, "items_path": "data", "fields": {
        **spec["fields"], "id": "laporan_terakhir.noticenumber",
        "notice_number": "laporan_terakhir.noticenumber",
    }}
    rows = n.mapped(payload, mapping, "volcano", require_id=True)
    for row in rows:
        row["id"] = "magma:volcano:" + code + ":" + row["notice_number"]
    target = cursor.get("target") or codes[code]
    progress[code] = {"through": end, "head": target} if complete else {
        **cursor, "start": start, "end": end, "page": page + 1, "target": target,
    }
    return {"volcanoes": progress, "last_code": code,
            "complete": all(progress.get(item, {}).get("through") for item in codes)}, rows


async def sync_magma(service):
    """Run one page per due job. Dashboard requests never call this worker."""
    specs = {}
    for name in DOMAINS:
        try:
            specs[name] = service.spec(name)
        except FeedError:
            continue
    if not specs:
        return
    store = service.magma_store
    with store.worker() as acquired:
        if not acquired:
            return
        now = time.time()
        today = datetime.now(WIB).date()
        gate_key = service.disk_key("magma:upstream")
        gate = await asyncio.to_thread(store.state, gate_key)
        if gate.get("next_run", 0) > now:
            return
        catalogs = [name for name, path in MAGMA_CATALOGS.items() if specs.get(name, {}).get("path") == path]
        jobs = [(name, "current") for name in specs] + [(name, "history") for name in catalogs]
        authenticated = False
        for name, mode in jobs:
            spec = specs[name]
            feed = service.disk_key("magma:" + name)
            key = feed if mode == "current" else feed + ":history"
            state = await asyncio.to_thread(store.state, key)
            if state.get("next_run", 0) > time.time() or (
                mode == "history" and name != "volcano" and state.get("complete")
            ):
                continue
            if not authenticated:
                try:
                    await service.bearer()
                except FeedError as exc:
                    store.save(gate_key, {
                        "next_run": time.time() + max(300, exc.retry_after or 0),
                        "error": {"state": exc.state, "message": exc.message},
                    })
                    return
                authenticated = True
            try:
                if name in catalogs and name != "volcano":
                    result, rows = await catalog_batch(service, spec, name, mode, state, today)
                elif mode == "history":
                    latest = await asyncio.to_thread(store.state, feed)
                    if not latest.get("data"):
                        continue
                    result, rows = await volcano_batch(service, spec, state, today, latest["data"])
                else:
                    result, rows = await snapshot_batch(service, spec, name)
            except (FeedError, ValueError, TypeError, KeyError, OverflowError) as exc:
                error = exc if isinstance(exc, FeedError) else FeedError(
                    "invalid_response", "Format respons MAGMA tidak sesuai kontrak."
                )
                failures = min(6, state.get("failures", 0) + 1)
                delay = max(300 * 2 ** (failures - 1), error.retry_after or 0)
                failure = {"next_run": time.time() + delay,
                           "error": {"state": error.state, "message": error.message}}
                store.save(key, {**state, **failure, "failures": failures})
                if error.status == 429:
                    store.save(gate_key, failure)
                    return
            else:
                store.save(key, result, feed, rows)
