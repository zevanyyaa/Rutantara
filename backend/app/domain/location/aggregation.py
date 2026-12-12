"""Agregasi kepadatan massa tanpa identitas."""

from __future__ import annotations

from collections import defaultdict

from app.domain.location.anonymize import to_grid


def aggregate_positions(
    positions: list[tuple[float, float]], grid_km: float = 0.5
) -> list[dict]:
    """Hitung kepadatan per sel grid (tanpa identitas)."""
    cells: dict[tuple[float, float], int] = defaultdict(int)
    for lat, lon in positions:
        cell = to_grid(lat, lon, grid_km)
        cells[cell] += 1
    return [
        {"lat": lat, "lon": lon, "jumlah": jumlah}
        for (lat, lon), jumlah in sorted(cells.items(), key=lambda x: -x[1])
    ]
