"""Model pengaturan sistem (ambang level, template, radius) - key/value JSON."""

from __future__ import annotations

from sqlalchemy import JSON, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Pengaturan(Base, TimestampMixin):
    __tablename__ = "pengaturan"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    value: Mapped[dict] = mapped_column(JSON)
    deskripsi: Mapped[str | None] = mapped_column(String(255))
