"""Model keluarga (workspace) + anggota + lokasi yang dibagikan."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, new_uuid, utcnow

# Mode sumber lokasi
LOKASI_SUMBER_TERJADWAL = "terjadwal"
LOKASI_SUMBER_MANUAL = "manual"
LOKASI_SUMBER_BENCANA = "bencana"


class Keluarga(Base, TimestampMixin):
    """Workspace satu keluarga."""

    __tablename__ = "keluarga"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    nama: Mapped[str] = mapped_column(String(120))
    owner_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kode_undangan: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    # Bagikan lokasi otomatis tiap N jam (dipicu dari perangkat anggota).
    interval_jam: Mapped[int] = mapped_column(Integer, default=3)
    berbagi_otomatis: Mapped[bool] = mapped_column(Boolean, default=True)


class AnggotaKeluarga(Base, TimestampMixin):
    """Anggota workspace keluarga (terhubung ke akun user)."""

    __tablename__ = "anggota_keluarga"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    keluarga_id: Mapped[str] = mapped_column(ForeignKey("keluarga.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    nama: Mapped[str] = mapped_column(String(120))
    telepon: Mapped[str | None] = mapped_column(String(32))
    peran: Mapped[str] = mapped_column(String(16), default="anggota")  # owner|anggota
    status: Mapped[str] = mapped_column(String(16), default="aktif")  # pending|aktif
    izin_lokasi_bencana: Mapped[bool] = mapped_column(Boolean, default=False)


class LokasiKeluarga(Base):
    """Lokasi yang dibagikan anggota ke keluarganya.

    Satu baris per (user, keluarga) berisi posisi terakhir. Kondisi aktif:
    - ``berakhir_pada`` NULL atau di masa depan -> lokasi masih dibagikan.
    - ``berakhir_pada`` di masa lalu          -> berbagi sudah dihentikan.
    Sumber: ``terjadwal`` (otomatis tiap beberapa jam), ``manual``, ``bencana``.
    """

    __tablename__ = "lokasi_keluarga"
    __table_args__ = (
        UniqueConstraint("user_id", "keluarga_id", name="uq_lokasi_keluarga_user_keluarga"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    keluarga_id: Mapped[str] = mapped_column(ForeignKey("keluarga.id", ondelete="CASCADE"), index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    akurasi_m: Mapped[float | None] = mapped_column(Float)
    sumber: Mapped[str] = mapped_column(String(16), default=LOKASI_SUMBER_TERJADWAL)
    dimulai_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    diperbarui_pada: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    berakhir_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
