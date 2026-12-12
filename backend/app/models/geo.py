"""Model geo: titik aman dan zona (poligon disimpan sebagai GeoJSON)."""

from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class TitikAman(Base, TimestampMixin):
    """Titik aman (shelter, titik kumpul, RS, tanah tinggi)."""

    __tablename__ = "titik_aman"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nama: Mapped[str] = mapped_column(String(200))
    jenis: Mapped[str] = mapped_column(String(32), index=True)
    lat: Mapped[float] = mapped_column(Float, index=True)
    lon: Mapped[float] = mapped_column(Float, index=True)
    elevasi_m: Mapped[float | None] = mapped_column(Float)
    kapasitas: Mapped[int | None] = mapped_column(Integer)
    alamat: Mapped[str | None] = mapped_column(Text)
    wilayah: Mapped[str | None] = mapped_column(String(48), index=True)
    is_aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    sumber: Mapped[str | None] = mapped_column(String(32))  # osm, bnpb, manual
    meta: Mapped[dict | None] = mapped_column(JSON)


class Zona(Base, TimestampMixin):
    """Zona (rawan gempa, tsunami, pesisir) berupa poligon GeoJSON."""

    __tablename__ = "zona"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nama: Mapped[str] = mapped_column(String(200))
    jenis: Mapped[str] = mapped_column(String(32), index=True)  # tsunami|rawan_gempa|pesisir
    geometri: Mapped[dict] = mapped_column(JSON)  # GeoJSON geometry
    tingkat: Mapped[str | None] = mapped_column(String(16))
    is_aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    meta: Mapped[dict | None] = mapped_column(JSON)
