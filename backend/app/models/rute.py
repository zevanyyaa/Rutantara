"""Model cache rute yang dihitung (opsional, untuk audit/performa)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utcnow


class RuteCache(Base):
    __tablename__ = "rute_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(36), index=True)
    mode: Mapped[str] = mapped_column(String(8))
    dari_lat: Mapped[float] = mapped_column(Float)
    dari_lon: Mapped[float] = mapped_column(Float)
    titik_aman_id: Mapped[int | None] = mapped_column(Integer)
    jarak_m: Mapped[float | None] = mapped_column(Float)
    durasi_detik: Mapped[float | None] = mapped_column(Float)
    geometri: Mapped[dict | None] = mapped_column(JSON)
    sumber_engine: Mapped[str | None] = mapped_column(String(16))  # osrm|fallback
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
