"""Skema umum: pagination, error, bbox, maupun enum label."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Paginasi(BaseModel):
    page: int = 1
    size: int = 20
    total: int = 0
    pages: int = 0


class Halaman(BaseModel, Generic[T]):
    items: list[T]
    paginasi: Paginasi


class PesanRespons(BaseModel):
    pesan: str
    detail: str | None = None


class ErrorRespons(BaseModel):
    error: str
    detail: str | None = None
    request_id: str | None = None


class BboxParam(BaseModel):
    """Bounding box: min_lon,min_lat,max_lon,max_lat."""

    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

    @classmethod
    def parse(cls, raw: str | None) -> BboxParam | None:
        if not raw:
            return None
        parts = [float(x) for x in raw.split(",")]
        if len(parts) != 4:
            raise ValueError("bbox harus 4 angka: min_lon,min_lat,max_lon,max_lat")
        return cls(min_lon=parts[0], min_lat=parts[1], max_lon=parts[2], max_lat=parts[3])


class Koordinat(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
