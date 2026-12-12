"""E2E: skenario tsunami -> bencana DARURAT + status pesisir & alert."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.e2e


async def _admin(client, db):
    from app.core.security import hash_password
    from app.repositories.user import UserRepository

    repo = UserRepository(db)
    u = await repo.create(email="adm2@x.id", password_hash="!", nama="Adm", role="admin")
    u.password_hash = hash_password("Admin12345")
    u.email_terverifikasi = True
    await db.commit()
    r = await client.post("/api/v1/auth/login", json={"email": "adm2@x.id", "password": "Admin12345"})
    return r.json()


async def test_tsunami_flow(client, db):
    tokens = await _admin(client, db)
    h = {"Authorization": f"Bearer {tokens['access_token']}"}

    # seed satu titik aman (tanah tinggi) dekat Banda Aceh
    from app.repositories.geo import TitikAmanRepository

    await TitikAmanRepository(db).create(
        nama="Bukit Banda Aceh", jenis="tanah_tinggi", lat=5.6, lon=95.4,
        elevasi_m=40, kapasitas=1000,
    )
    await db.commit()

    r = await client.post("/api/v1/admin/simulasi",
                          json={"skenario": "tsunami"}, headers=h)
    assert r.status_code == 200
    assert r.json()["level"] == "darurat"

    # buat warga pesisir (Banda Aceh)
    await client.post("/api/v1/auth/register",
                      json={"email": "p@x.id", "password": "Rahasia123", "nama": "P"})
    lr = await client.post("/api/v1/auth/login", json={"email": "p@x.id", "password": "Rahasia123"})
    wh = {"Authorization": f"Bearer {lr.json()['access_token']}"}
    # Banda Aceh pesisir
    await client.put("/api/v1/user/me", json={"lat": 5.55, "lon": 95.32}, headers=wh)

    p = await client.get("/api/v1/user/pesisir/status", headers=wh)
    assert p.status_code == 200
    body = p.json()
    assert body["is_pesisir"] is True
    assert body["potensi_tsunami"] is True
    # jalur evakuasi harus berbentuk objek rute lengkap (regresi validasi respons)
    jalur = body.get("jalur_evakuasi")
    if jalur is not None:
        assert isinstance(jalur["utama"]["tujuan"], dict)
        assert "nama" in jalur["utama"]["tujuan"]
        assert jalur["utama"]["sumber"] in ("osrm", "fallback")
