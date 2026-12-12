"""Model laporan warga, check-in keluarga, dan laporan gempa dirasakan."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, new_uuid, utcnow


class Laporan(Base, TimestampMixin):
    """Laporan warga (merasakan gempa, kerusakan, dll)."""

    __tablename__ = "laporan"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    gempa_id: Mapped[str | None] = mapped_column(String(36), index=True)
    jenis: Mapped[str] = mapped_column(String(32), default="merasakan")
    intensitas: Mapped[str | None] = mapped_column(String(16))  # MMI
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    wilayah: Mapped[str | None] = mapped_column(String(48))
    deskripsi: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="baru", index=True)
    diverifikasi_oleh: Mapped[str | None] = mapped_column(String(36))
    waktu_lapor: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CheckInKeluarga(Base, TimestampMixin):
    """Check-in 'saya aman' untuk keluarga."""

    __tablename__ = "checkin_keluarga"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    bencana_id: Mapped[str | None] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(16), default="aman")  # aman|butuh_bantuan
    pesan: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class KontakKeluarga(Base, TimestampMixin):
    """Anggota keluarga yang dipantau."""

    __tablename__ = "kontak_keluarga"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    nama: Mapped[str] = mapped_column(String(120))
    telepon: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    is_anak: Mapped[bool] = mapped_column(Boolean, default=False)
