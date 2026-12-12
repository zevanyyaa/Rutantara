"""Model instansi/organisasi (BPBD, BMKG, relawan, dll)."""

from __future__ import annotations

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Instansi(Base, TimestampMixin):
    __tablename__ = "instansi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nama: Mapped[str] = mapped_column(String(160), unique=True)
    jenis: Mapped[str | None] = mapped_column(String(64))
    wilayah: Mapped[str | None] = mapped_column(String(48))
    kontak: Mapped[str | None] = mapped_column(String(120))
    alamat: Mapped[str | None] = mapped_column(Text)
    is_aktif: Mapped[bool] = mapped_column(default=True)
