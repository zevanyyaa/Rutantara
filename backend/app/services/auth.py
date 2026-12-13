"""Layanan autentikasi: register, login, refresh, verify, reset, hapus akun."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import Role
from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.core.exceptions import (
    AuthError,
    ConflictError,
    NotFoundError,
    TidakTersediaError,
    ValidationErrorR,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
)
from app.domain.alerting.channels.base import AlertMessage, Recipient
from app.domain.alerting.channels.email import EmailChannel
from app.models.user import User
from app.repositories.user import RefreshTokenRepository, UserRepository

log = get_logger(__name__)
_s = get_settings()


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.refresh = RefreshTokenRepository(session)

    async def register(
        self, email: str, password: str, nama: str, telepon: str | None = None
    ) -> bool:
        validate_password_strength(password)
        existing = await self.users.get_by_email(email)
        if existing:
            raise ConflictError("Email sudah terdaftar")
        user = await self.users.create(
            email=email,
            password_hash=hash_password(password),
            nama=nama,
            role=Role.WARGA.value,
            telepon=telepon,
        )
        token = await self._issue_email_token(
            user.id, "verify_email", _s.verify_email_expire_hours * 60
        )
        await self.session.commit()
        return await self._send_account_email(
            user, token, "verifikasi.html", "Verifikasi email Rutantara"
        )

    async def login(
        self, email: str, password: str, user_agent: str | None = None
    ) -> tuple[User, str, str, int]:
        user = await self.users.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise AuthError("Email atau password salah")
        if not user.is_aktif or user.dihapus_pada is not None:
            raise AuthError("Akun tidak aktif")
        access, expires_in = create_access_token(user.id, user.role)
        jti = _new_jti()
        refresh_token, refresh_exp = create_refresh_token(user.id, jti)
        await self.refresh.add(
            user_id=user.id,
            token_hash=hash_token(refresh_token),
            jti=jti,
            expires_at=refresh_exp,
            user_agent=user_agent,
        )
        await self.session.commit()
        return user, access, refresh_token, expires_in

    async def refresh_tokens(
        self, refresh_token: str, user_agent: str | None = None
    ) -> tuple[str, str, int]:
        payload = decode_token(refresh_token, expected_type="refresh")
        token_hash = hash_token(refresh_token)
        stored = await self.refresh.get(token_hash)
        if stored is None or stored.revoked:
            raise AuthError("Refresh token tidak valid")
        if stored.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
            raise AuthError("Refresh token kedaluwarsa")
        user = await self.users.get(payload["sub"])
        if not user or not user.is_aktif:
            raise AuthError("Akun tidak valid")

        # Rotasi: cabut token lama, terbitkan baru
        new_jti = _new_jti()
        new_refresh, refresh_exp = create_refresh_token(user.id, new_jti)
        await self.refresh.revoke(stored, replaced_by=new_jti)
        await self.refresh.add(
            user_id=user.id,
            token_hash=hash_token(new_refresh),
            jti=new_jti,
            expires_at=refresh_exp,
            user_agent=user_agent,
        )
        access, expires_in = create_access_token(user.id, user.role)
        await self.session.commit()
        return access, new_refresh, expires_in

    async def verify_email(self, token: str) -> None:
        token_hash = hash_token(token)
        row = await self.users.get_email_token(token_hash, "verify_email")
        if row is None:
            raise ValidationErrorR("Token verifikasi tidak valid")
        if row.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
            raise ValidationErrorR("Token verifikasi kedaluwarsa")
        user = await self.users.get(row.user_id)
        if user is None:
            raise NotFoundError("Pengguna tidak ditemukan")
        user.email_terverifikasi = True
        row.used = True
        await self.session.commit()

    async def request_reset(self, email: str) -> None:
        # Checked before the account lookup, so the answer reveals nothing about the email.
        if not EmailChannel().is_configured() or _s.public_base_url is None:
            raise TidakTersediaError("Reset lewat email belum tersedia. Hubungi admin Rutantara.")
        user = await self.users.get_by_email(email)
        if not user or not user.is_aktif or user.dihapus_pada is not None:
            return
        raw = await self._issue_email_token(
            user.id, "reset_password", _s.reset_password_expire_minutes
        )
        await self.session.commit()
        await self._send_account_email(
            user, raw, "lupa-password.html", "Atur ulang kata sandi Rutantara"
        )

    async def _send_account_email(self, user: User, token: str, page: str, subject: str) -> bool:
        channel = EmailChannel()
        if not channel.is_configured() or _s.public_base_url is None:
            return False
        base = str(_s.public_base_url).rstrip("/")
        link = f"{base}/app/public/{page}#{urlencode({'token': token})}"
        body = f"Buka tautan berikut untuk melanjutkan.\n\n{link}\n\nAbaikan jika Anda tidak meminta ini."
        result = await channel.send(
            Recipient(user_id=user.id, email=user.email),
            AlertMessage(subjek=subject, judul=subject, isi=body, level=""),
        )
        return result.berhasil

    async def confirm_reset(self, token: str, password_baru: str) -> None:
        validate_password_strength(password_baru)
        token_hash = hash_token(token)
        row = await self.users.get_email_token(token_hash, "reset_password")
        if row is None:
            raise ValidationErrorR("Token reset tidak valid")
        if row.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
            raise ValidationErrorR("Token reset kedaluwarsa")
        user = await self.users.get(row.user_id)
        if user is None:
            raise NotFoundError("Pengguna tidak ditemukan")
        user.password_hash = hash_password(password_baru)
        row.used = True
        await self.refresh.revoke_all_for_user(user.id)
        await self.session.commit()

    async def delete_account(self, user_id: str) -> None:
        user = await self.users.get(user_id)
        if user is None:
            raise NotFoundError("Pengguna tidak ditemukan")
        if user.role == Role.ADMIN.value:
            raise ValidationErrorR("Akun admin tidak dapat dihapus via endpoint ini")
        await self.users.soft_delete(user)
        await self.refresh.revoke_all_for_user(user_id)
        await self.session.commit()

    async def _issue_email_token(self, user_id: str, jenis: str, minutes: int) -> str:
        from app.utils.ids import random_token

        raw = random_token(32)
        expires = datetime.now(UTC) + timedelta(minutes=minutes)
        await self.users.add_email_token(user_id, hash_token(raw), jenis, expires)
        return raw


def _new_jti() -> str:
    from app.utils.ids import short_id

    return short_id(32)
