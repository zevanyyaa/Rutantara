"""Model alert (kampanye) dan pelacakan delivery per penerima."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, new_uuid, utcnow


class Alert(Base, TimestampMixin):
    """Satu kampanye alert."""

    __tablename__ = "alert"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bencana_id: Mapped[str | None] = mapped_column(
        ForeignKey("bencana.id", ondelete="SET NULL"), index=True
    )
    dibuat_oleh: Mapped[str | None] = mapped_column(String(36))

    level: Mapped[str] = mapped_column(String(16))
    judul: Mapped[str] = mapped_column(String(255))
    isi: Mapped[str] = mapped_column(Text)
    kanal: Mapped[str] = mapped_column(String(64), default="push,email")

    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    target: Mapped[dict | None] = mapped_column(JSON)  # filter targeting
    jumlah_penerima: Mapped[int] = mapped_column(Integer, default=0)

    terjadwal_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terkirim_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ditarik_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlertDelivery(Base, TimestampMixin):
    """Status pengiriman per penerima per kanal."""

    __tablename__ = "alert_delivery"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(
        ForeignKey("alert.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kanal: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    percobaan: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    terkirim_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token_dedup: Mapped[str | None] = mapped_column(String(128), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
