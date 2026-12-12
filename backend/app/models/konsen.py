"""Model konsen pengguna (UU PDP)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utcnow

# Jenis konsen
KONSEN_LOKASI = "lokasi"
KONSEN_LOKASI_BENCANA = "lokasi_bencana"
KONSEN_LOKASI_KELUARGA = "lokasi_keluarga"
KONSEN_ALERT_PUSH = "alert_push"
KONSEN_ALERT_EMAIL = "alert_email"
KONSEN_MARKETING = "marketing"


class Konsen(Base):
    """Catatan persetujuan per jenis data."""

    __tablename__ = "konsen"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    jenis: Mapped[str] = mapped_column(String(32), index=True)
    disetujui: Mapped[bool] = mapped_column(Boolean, default=False)
    versi_kebijakan: Mapped[str] = mapped_column(String(16), default="1.0")
    waktu_setuju: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    waktu_tarik: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
