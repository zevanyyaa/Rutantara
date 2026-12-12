"""Task refresh geodata (regenerasi geojson + reload cache poligon)."""

from __future__ import annotations

from app.config.logging_conf import get_logger

log = get_logger(__name__)


async def refresh_geodata() -> dict:
    """Muat ulang cache poligon (mis. setelah admin mengubah zona)."""
    from app.domain.geo.polygon import reset_cache

    reset_cache()
    log.info("geodata_cache_reset")
    return {"status": "ok", "pesan": "Cache geodata dimuat ulang"}
