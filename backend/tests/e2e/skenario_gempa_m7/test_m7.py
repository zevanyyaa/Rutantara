"""E2E: skenario gempa M7 -> bencana DARURAT -> status user."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.e2e


async def _admin(client, db):
    from app.core.security import hash_password
    from app.repositories.user import UserRepository

    repo = UserRepository(db)
    u = await repo.create(email="adm@x.id", password_hash="!", nama="Adm", role="admin")
    u.password_hash = hash_password("Admin12345")
    u.email_terverifikasi = True
    await db.commit()
    r = await client.post("/api/v1/auth/login", json={"email": "adm@x.id", "password": "Admin12345"})
    return r.json()


async def test_m7_darurat_flow(client, db):
    tokens = await _admin(client, db)
    h = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Jalankan simulasi gempa M7.0 Palu
    r = await client.post("/api/v1/admin/simulasi",
                          json={"skenario": "gempa_m7", "magnitudo": 7.0}, headers=h)
    assert r.status_code == 200
    assert r.json()["level"] == "darurat"

    # Daftar & login warga dalam radius
    await client.post("/api/v1/auth/register",
                      json={"email": "w@x.id", "password": "Rahasia123", "nama": "W"})
    lr = await client.post("/api/v1/auth/login", json={"email": "w@x.id", "password": "Rahasia123"})
    wt = lr.json()
    wh = {"Authorization": f"Bearer {wt['access_token']}"}
    # atur posisi dekat epicenter (Palu ~ -0.9,119.85)
    await client.put("/api/v1/user/me", json={"lat": -0.9, "lon": 119.86}, headers=wh)

    status = await client.get("/api/v1/user/status", headers=wh)
    assert status.status_code == 200
    body = status.json()
    assert body["status_bencana"]["level"] == "darurat"
    assert body["status_bencana"]["jarak_km"] is not None

    # Bencana muncul di daftar aktif admin
    b = await client.get("/api/v1/admin/bencana?status=aktif", headers=h)
    assert b.status_code == 200
    assert len(b.json()) >= 1

    # Akhiri bencana
    bid = body["status_bencana"]["bencana_id"]
    end = await client.patch(f"/api/v1/admin/bencana/{bid}", json={"akhiri": True}, headers=h)
    assert end.status_code == 200
    assert end.json()["status"] == "selesai"
