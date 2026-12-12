"""Model sumber data (status katalog) dan jejak sumber gempa."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utcnow


class SumberStatus(Base, TimestampMixin):
    """Status kesehatan tiap sumber data (ISC/USGS/EMSC/BMKG)."""

    __tablename__ = "sumber_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nama: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(16), default="unknown")
    aktif: Mapped[bool] = mapped_column(default=True)
    terakhir_sukses: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terakhir_error: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pesan_error: Mapped[str | None] = mapped_column(Text)
    jumlah_event_terakhir: Mapped[int] = mapped_column(Integer, default=0)
    latensi_ms: Mapped[float | None] = mapped_column(Float)
    meta: Mapped[dict | None] = mapped_column(JSON)


class GempaSumber(Base, TimestampMixin):
    """Jejak asal event: event kanonik bisa berasal dari beberapa sumber."""

    __tablename__ = "gempa_sumber"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gempa_id: Mapped[str] = mapped_column(
        ForeignKey("gempa.id", ondelete="CASCADE"), index=True
    )
    sumber: Mapped[str] = mapped_column(String(16), index=True)
    sumber_event_id: Mapped[str | None] = mapped_column(String(128))
    sumber_magnitudo: Mapped[float | None] = mapped_column(Float)
    sumber_waktu_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_primary: Mapped[bool] = mapped_column(default=False)
    tanggal_ambil: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
