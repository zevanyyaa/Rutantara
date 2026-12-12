"""Model live location (posisi sementara + agregasi anonim)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utcnow


class LiveLokasi(Base):
    """Posisi live pengguna selama bencana aktif. TTL + dihapus saat selesai."""

    __tablename__ = "live_lokasi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    bencana_id: Mapped[str | None] = mapped_column(String(36), index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    akurasi_m: Mapped[float | None] = mapped_column(Float)
    diperbarui_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LokasiAgregat(Base):
    """Agregasi kepadatan tanpa identitas (grid)."""

    __tablename__ = "lokasi_agregat"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bencana_id: Mapped[str | None] = mapped_column(String(36), index=True)
    grid_lat: Mapped[float] = mapped_column(Float)
    grid_lon: Mapped[float] = mapped_column(Float)
    jumlah: Mapped[int] = mapped_column(Integer, default=0)
    diperbarui_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
