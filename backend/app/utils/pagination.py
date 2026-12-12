"""Helper paginasi."""

from __future__ import annotations

import math

from app.schemas.common import Paginasi

MAX_PAGE_SIZE = 200


def normalize(page: int, size: int) -> tuple[int, int, int]:
    """Kembalikan (page, size, offset)."""
    page = max(1, page or 1)
    size = min(max(1, size or 20), MAX_PAGE_SIZE)
    offset = (page - 1) * size
    return page, size, offset


def build(total: int, page: int, size: int) -> Paginasi:
    pages = math.ceil(total / size) if size else 0
    return Paginasi(page=page, size=size, total=total, pages=pages)
