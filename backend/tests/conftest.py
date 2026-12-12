"""Fixture test: DB in-memory, klien HTTP, user seed."""

from __future__ import annotations

import os

os.environ["DB_URL"] = "sqlite+aiosqlite:///./_test_rutantara.db"
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import async_session_factory, engine  # noqa: E402
from app.models import load_all_models  # noqa: E402

load_all_models()


@pytest.fixture(scope="function")
async def db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with async_session_factory() as session:
        yield session


@pytest.fixture(scope="function")
async def client(db):
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture(autouse=True)
def _clean_caches():
    from app.domain.alerting import dedupe, throttle

    dedupe.reset()
    throttle.reset_throttle()
    yield
