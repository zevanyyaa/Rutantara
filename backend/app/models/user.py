"""Model pengguna, sesi token, dan perangkat."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, new_uuid, utcnow


class User(Base, TimestampMixin):
    """Akun pengguna (warga/petugas/admin)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    nama: Mapped[str] = mapped_column(String(120), default="")
    telepon: Mapped[str | None] = mapped_column(String(32))

    role: Mapped[str] = mapped_column(String(16), default="warga", index=True)
    instansi_id: Mapped[int | None] = mapped_column(ForeignKey("instansi.id"))
    wilayah_tugas: Mapped[str | None] = mapped_column(String(48))

    # Profil
    alamat: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column()
    lon: Mapped[float | None] = mapped_column()
    kontak_darurat_nama: Mapped[str | None] = mapped_column(String(120))
    kontak_darurat_telepon: Mapped[str | None] = mapped_column(String(32))

    is_aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    email_terverifikasi: Mapped[bool] = mapped_column(Boolean, default=False)
    # Setelah dihapus akun: anonimisasi (tidak hard-delete karena referensi audit)
    dihapus_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Peta peran pesisir (di-cache)
    is_pesisir: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    meta: Mapped[dict | None] = mapped_column(JSON)


class RefreshToken(Base):
    """Refresh token untuk rotasi (simpan hash, bukan token mentah)."""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    jti: Mapped[str] = mapped_column(String(64), index=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    replaced_by: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))


class EmailToken(Base):
    """Token verifikasi email / reset password (hash)."""

    __tablename__ = "email_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    jenis: Mapped[str] = mapped_column(String(24))  # verify_email | reset_password
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PushSubscription(Base, TimestampMixin):
    """Langganan Web Push per perangkat."""

    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(Text)
    p256dh: Mapped[str] = mapped_column(Text)
    auth: Mapped[str] = mapped_column(Text)
    user_agent: Mapped[str | None] = mapped_column(String(255))
    is_aktif: Mapped[bool] = mapped_column(Boolean, default=True)


class Perangkat(Base, TimestampMixin):
    """Perangkat pengguna (untuk PWA & preferensi)."""

    __tablename__ = "perangkat"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    nama: Mapped[str | None] = mapped_column(String(120))
    platform: Mapped[str | None] = mapped_column(String(64))
    push_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
