"""Integration test alur utama API."""

from __future__ import annotations


async def _register_and_login(client, email="warga@contoh.id", nama="Warga"):
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Rahasia123", "nama": nama},
    )
    assert r.status_code == 201, r.text
    r = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": "Rahasia123"}
    )
    assert r.status_code == 200, r.text

    class FakeResp:
        pass

    return r.json()


async def _make_admin(db, email="admin@rutantara.id"):
    from app.repositories.user import UserRepository

    repo = UserRepository(db)
    u = await repo.create(email=email, password_hash="!", nama="Admin", role="admin")
    u.email_terverifikasi = True
    await db.commit()
    return u


async def _login_admin(client, db):
    from app.core.security import hash_password
    from app.repositories.user import UserRepository

    repo = UserRepository(db)
    u = await repo.get_by_email("admin@rutantara.id")
    u.password_hash = hash_password("Admin12345")
    u.email_terverifikasi = True
    await db.commit()
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@rutantara.id", "password": "Admin12345"},
    )
    assert r.status_code == 200, r.text
    return r.json()


async def test_health(client):
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] in ("ok", "degraded")


async def test_register_login_me(client):
    tokens = await _register_and_login(client)
    r = await client.get(
        "/api/v1/user/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert r.status_code == 200
    assert r.json()["email"] == "warga@contoh.id"


async def test_register_duplicate(client):
    await _register_and_login(client)
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "warga@contoh.id", "password": "Rahasia123", "nama": "Dup"},
    )
    assert r.status_code == 409


async def test_gempa_public_empty(client):
    r = await client.get("/api/v1/gempa/terbaru")
    assert r.status_code == 200
    assert r.json() == []


async def test_public_endpoints(client):
    r = await client.get("/api/v1/batas")
    assert r.status_code == 200
    assert r.json()["type"] == "FeatureCollection"
    r = await client.get("/api/v1/sumber/status")
    assert r.status_code == 200
    assert len(r.json()) == 3


async def test_admin_simulation_creates_bencana(client, db):
    await _make_admin(db)
    tokens = await _login_admin(client, db)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    r = await client.post(
        "/api/v1/admin/simulasi",
        json={"skenario": "gempa_m7", "magnitudo": 7.2, "potensi_tsunami": True},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["level"] == "darurat"
    assert data["bencana_id"]

    # dashboard menunjukkan bencana aktif
    r = await client.get("/api/v1/admin/dashboard", headers=headers)
    assert r.status_code == 200
    assert len(r.json()["bencana_aktif"]) >= 1


async def test_user_status_with_bencana(client, db):
    # Buat bencana via simulasi sebagai admin
    await _make_admin(db)
    tokens_admin = await _login_admin(client, db)
    await client.post(
        "/api/v1/admin/simulasi",
        json={"skenario": "gempa_m7", "magnitudo": 7.0},
        headers={"Authorization": f"Bearer {tokens_admin['access_token']}"},
    )
    # Login warga
    tokens = await _register_and_login(client)
    r = await client.get(
        "/api/v1/user/status", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status_bencana"]["level"] in ("besar", "darurat")


async def test_konsen_update(client):
    tokens = await _register_and_login(client)
    h = {"Authorization": f"Bearer {tokens['access_token']}"}
    r = await client.post(
        "/api/v1/user/konsen",
        json={"jenis": "lokasi", "disetujui": True},
        headers=h,
    )
    assert r.status_code == 200
    assert r.json()["disetujui"] is True


async def test_lapor_gempa(client):
    tokens = await _register_and_login(client)
    h = {"Authorization": f"Bearer {tokens['access_token']}"}
    r = await client.post(
        "/api/v1/user/lapor",
        json={"jenis": "merasakan", "intensitas": "II-III", "lat": -6.2, "lon": 106.8},
        headers=h,
    )
    assert r.status_code == 201, r.text
    assert r.json()["intensitas"] == "III"


async def test_rate_limit_auth_disabled_in_test(client):
    # APP_ENV=test -> limiter disabled; hanya pastikan login salah 401
    r = await client.post(
        "/api/v1/auth/login", json={"email": "tidakada@contoh.id", "password": "x"}
    )
    assert r.status_code in (401, 422)


async def test_root_serves_dashboard_and_service_worker(client):
    root = await client.get("/")
    assert root.status_code == 200 and "geo-page" in root.text
    assert (await client.head("/")).status_code == 200
    worker = await client.get("/sw.js")
    assert worker.status_code == 200 and "service worker" in worker.text.lower()
    assert worker.headers["cache-control"] == "no-cache"


async def test_checkin_persists_in_history(client):
    tokens = await _register_and_login(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    result = await client.post("/api/v1/user/checkin", headers=headers, json={"status": "aman"})
    assert result.status_code == 201, result.text
    history = await client.get("/api/v1/user/checkin", headers=headers)
    assert history.json()[0]["id"] == result.json()["id"]


async def test_register_webhook_for_existing_client(client, db):
    await _make_admin(db)
    tokens = await _login_admin(client, db)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    url = "https://example.com/notifications"
    result = await client.post("/api/v1/integrasi/webhook", headers=headers, json={"url": url})
    assert result.status_code == 201, result.text
    hooks = await client.get("/api/v1/integrasi/webhook", headers=headers)
    assert result.json() in hooks.json()


async def test_poll_commits_before_publishing_and_deduplicates(db, monkeypatch):
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.core.events import EV_GEMPA_BARU, bus
    from app.db.session import async_session_factory
    from app.ingestion.fetchers.bmkg import BMKGFetcher
    from app.ingestion.normalize import RawEvent
    from app.models.gempa import Gempa
    from app.tasks.realtime_poll import poll_bmkg

    event = RawEvent("BMKG", datetime.now(UTC), -6.3, 106.8, 4.8, sumber_event_id="qa")
    published = []

    async def fetch(_self):
        return [event]

    async def publish(tipe, data):
        async with async_session_factory() as session:
            found = await session.scalar(select(Gempa).where(Gempa.id == data["gempa_id"]))
            assert found is not None
            published.append(tipe)

    monkeypatch.setattr(BMKGFetcher, "fetch_realtime", fetch)
    monkeypatch.setattr(bus, "publish", publish)
    first = await poll_bmkg()
    second = await poll_bmkg()
    assert (first["baru"], second["baru"], published) == (1, 0, [EV_GEMPA_BARU])
