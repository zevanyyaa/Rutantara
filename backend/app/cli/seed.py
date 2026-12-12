"""Seed data demo (instansi, titik aman, pengaturan, user contoh)."""

from __future__ import annotations

import asyncio

from app.config.logging_conf import configure_logging, get_logger
from app.db.seed.demo import seed_demo
from app.db.session import async_session_factory, init_models

log = get_logger(__name__)


async def main_async() -> None:
    await init_models()
    async with async_session_factory() as session:
        await seed_demo(session)
    print("Seed selesai.")


def main() -> None:
    configure_logging()
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
