"""Model bencana (lifecycle) dan riwayat level."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, new_uuid, utcnow


class Bencana(Base, TimestampMixin):
    """Satu kejadian bencana (bisa berdasar satu gempa pemicu)."""

    __tablename__ = "bencana"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    gempa_id: Mapped[str | None] = mapped_column(
        ForeignKey("gempa.id", ondelete="SET NULL"), index=True
    )

    level: Mapped[str] = mapped_column(String(16), default="biasa", index=True)
    status: Mapped[str] = mapped_column(String(16), default="aktif", index=True)

    judul: Mapped[str] = mapped_column(String(255))
    deskripsi: Mapped[str | None] = mapped_column(Text)
    potensi_tsunami: Mapped[bool] = mapped_column(default=False)
    wilayah: Mapped[str | None] = mapped_column(String(48))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    magnitudo: Mapped[float | None] = mapped_column(Float)
    radius_terdampak_km: Mapped[float] = mapped_column(Float, default=100.0)

    mulai_pada: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    selesai_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    diakhiri_oleh: Mapped[str | None] = mapped_column(String(36))

    meta: Mapped[dict | None] = mapped_column(JSON)


class LevelHistory(Base, TimestampMixin):
    """Catatan perubahan level bencana (audit lifecycle)."""

    __tablename__ = "level_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bencana_id: Mapped[str] = mapped_column(
        ForeignKey("bencana.id", ondelete="CASCADE"), index=True
    )
    level_lama: Mapped[str | None] = mapped_column(String(16))
    level_baru: Mapped[str] = mapped_column(String(16))
    alasan: Mapped[str | None] = mapped_column(Text)
    oleh_user_id: Mapped[str | None] = mapped_column(String(36))
    otomatis: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
