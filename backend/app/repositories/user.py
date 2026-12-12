"""Repository pengguna, konsen, push, perangkat."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.konsen import Konsen
from app.models.user import EmailToken, Perangkat, PushSubscription, RefreshToken, User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email.lower()))

    async def create(
        self,
        email: str,
        password_hash: str,
        nama: str,
        role: str = "warga",
        telepon: str | None = None,
    ) -> User:
        user = User(
            email=email.lower(),
            password_hash=password_hash,
            nama=nama,
            role=role,
            telepon=telepon,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def update(self, user: User, **fields) -> User:
        for k, v in fields.items():
            if hasattr(user, k) and v is not None:
                setattr(user, k, v)
        await self.session.flush()
        return user

    async def query(
        self,
        role: str | None = None,
        q: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[User], int]:
        stmt = select(User)
        if role:
            stmt = stmt.where(User.role == role)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where((User.email.ilike(like)) | (User.nama.ilike(like)))
        total = await self.session.scalar(
            select(func.count()).select_from(stmt.subquery())
        ) or 0
        stmt = stmt.order_by(User.created_at.desc()).offset((page - 1) * size).limit(size)
        rows = (await self.session.scalars(stmt)).all()
        return list(rows), int(total)

    async def all_active(self) -> list[User]:
        rows = await self.session.scalars(
            select(User).where(User.is_aktif.is_(True), User.dihapus_pada.is_(None))
        )
        return list(rows)

    async def soft_delete(self, user: User) -> None:
        """Anonimisasi data pribadi (hak hapus akun)."""
        user.email = f"deleted-{user.id}@rutantara.local"
        user.nama = "Pengguna Dihapus"
        user.telepon = None
        user.alamat = None
        user.lat = None
        user.lon = None
        user.kontak_darurat_nama = None
        user.kontak_darurat_telepon = None
        user.password_hash = "!"
        user.is_aktif = False
        user.dihapus_pada = datetime.now(UTC)
        await self.session.flush()

    # ---------- Konsen ----------
    async def get_konsen(self, user_id: str) -> dict[str, bool]:
        rows = (
            await self.session.scalars(select(Konsen).where(Konsen.user_id == user_id))
        ).all()
        return {r.jenis: r.disetujui for r in rows}

    async def set_konsen(
        self, user_id: str, jenis: str, disetujui: bool, versi: str = "1.0"
    ) -> Konsen:
        row = await self.session.scalar(
            select(Konsen).where(Konsen.user_id == user_id, Konsen.jenis == jenis)
        )
        now = datetime.now(UTC)
        if row is None:
            row = Konsen(user_id=user_id, jenis=jenis, disetujui=disetujui, versi_kebijakan=versi)
            self.session.add(row)
        else:
            row.disetujui = disetujui
            row.versi_kebijakan = versi
        if disetujui:
            row.waktu_setuju = now
            row.waktu_tarik = None
        else:
            row.waktu_tarik = now
        await self.session.flush()
        return row

    # ---------- Push subscription ----------
    async def add_push(self, user_id: str, endpoint: str, p256dh: str, auth: str,
                       user_agent: str | None = None) -> PushSubscription:
        existing = await self.session.scalar(
            select(PushSubscription).where(
                PushSubscription.user_id == user_id, PushSubscription.endpoint == endpoint
            )
        )
        if existing:
            existing.p256dh = p256dh
            existing.auth = auth
            existing.is_aktif = True
            await self.session.flush()
            return existing
        sub = PushSubscription(
            user_id=user_id, endpoint=endpoint, p256dh=p256dh, auth=auth, user_agent=user_agent
        )
        self.session.add(sub)
        await self.session.flush()
        return sub

    async def get_push_subs(self, user_id: str) -> list[PushSubscription]:
        rows = await self.session.scalars(
            select(PushSubscription).where(
                PushSubscription.user_id == user_id, PushSubscription.is_aktif.is_(True)
            )
        )
        return list(rows)

    async def add_perangkat(self, user_id: str, nama: str | None, platform: str | None,
                            push_enabled: bool) -> Perangkat:
        dev = Perangkat(user_id=user_id, nama=nama, platform=platform, push_enabled=push_enabled)
        self.session.add(dev)
        await self.session.flush()
        return dev

    # ---------- Email token ----------
    async def add_email_token(self, user_id: str, token_hash: str, jenis: str,
                              expires_at: datetime) -> EmailToken:
        token = EmailToken(
            user_id=user_id, token_hash=token_hash, jenis=jenis, expires_at=expires_at
        )
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_email_token(self, token_hash: str, jenis: str) -> EmailToken | None:
        return await self.session.scalar(
            select(EmailToken).where(
                EmailToken.token_hash == token_hash,
                EmailToken.jenis == jenis,
                EmailToken.used.is_(False),
            )
        )


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, user_id: str, token_hash: str, jti: str,
                  expires_at: datetime, user_agent: str | None = None) -> RefreshToken:
        token = RefreshToken(
            user_id=user_id, token_hash=token_hash, jti=jti,
            expires_at=expires_at, user_agent=user_agent,
        )
        self.session.add(token)
        await self.session.flush()
        return token

    async def get(self, token_hash: str) -> RefreshToken | None:
        return await self.session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )

    async def revoke(self, token: RefreshToken, replaced_by: str | None = None) -> None:
        token.revoked = True
        token.replaced_by = replaced_by
        await self.session.flush()

    async def revoke_all_for_user(self, user_id: str) -> None:
        await self.session.execute(
            delete(RefreshToken).where(RefreshToken.user_id == user_id)
        )
