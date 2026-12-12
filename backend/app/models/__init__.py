"""Model SQLAlchemy. Panggil load_all_models() sebelum create_all/metadata."""

from __future__ import annotations

_LOADED = False


def load_all_models() -> None:
    """Import semua modul model agar terdaftar di metadata."""
    global _LOADED
    if _LOADED:
        return
    # Import berurutan (paling sedikit dependensi dulu).
    from app.models import (  # noqa: F401
        alert,
        apikey,
        audit,
        bencana,
        gempa,
        geo,
        keluarga,
        konsen,
        laporan,
        lokasi,
        organisasi,
        pengaturan,
        rute,
        sumber,
        user,
    )

    _LOADED = True


__all__ = ["load_all_models"]
