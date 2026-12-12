"""Buat akun admin via CLI (admin TIDAK bisa daftar sendiri).

Usage:
    python -m app.cli.create_admin --email admin@rutantara.id --nama Admin
"""

from __future__ import annotations

import argparse
import asyncio
import getpass

from app.config.constants import Role
from app.config.logging_conf import configure_logging, get_logger
from app.core.security import hash_password
from app.db.session import async_session_factory, init_models
from app.repositories.user import UserRepository

log = get_logger(__name__)


async def create_admin(email: str, password: str, nama: str) -> None:
    await init_models()
    async with async_session_factory() as session:
        repo = UserRepository(session)
        existing = await repo.get_by_email(email)
        if existing:
            existing.role = Role.ADMIN.value
            existing.password_hash = hash_password(password)
            existing.email_terverifikasi = True
            existing.is_aktif = True
            await session.commit()
            log.info("admin_diperbarui", email=email)
            print(f"Admin diperbarui: {email}")
            return
        user = await repo.create(
            email=email,
            password_hash=hash_password(password),
            nama=nama,
            role=Role.ADMIN.value,
        )
        user.email_terverifikasi = True
        await session.commit()
        log.info("admin_dibuat", email=email)
        print(f"Admin dibuat: {email} (id={user.id})")


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Buat akun admin Rutantara")
    parser.add_argument("--email", required=True)
    parser.add_argument("--nama", default="Administrator")
    parser.add_argument("--password", default=None, help="Kosongkan untuk prompt aman")
    args = parser.parse_args()

    password = args.password
    if not password:
        password = getpass.getpass("Password admin: ")
        confirm = getpass.getpass("Ulangi password: ")
        if password != confirm:
            raise SystemExit("Password tidak cocok")
    if len(password) < 8:
        raise SystemExit("Password minimal 8 karakter")

    asyncio.run(create_admin(args.email, password, args.nama))


if __name__ == "__main__":
    main()
