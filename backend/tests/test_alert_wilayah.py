"""Test pemicu alert: wilayah pengguna dan anggota workspace keluarga."""

from __future__ import annotations

import pytest

from app.models.bencana import Bencana

PASSWORD = "rahasia123"
PADANG = (-0.95, 100.35)
JOGJA = (-7.80, 110.35)


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _daftar(client, email: str, nama: str, lat: float, lon: float) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nama": nama},
    )
    assert r.status_code == 201, r.text
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    r = await client.put("/api/v1/user/me", json={"lat": lat, "lon": lon}, headers=_headers(token))
    assert r.status_code == 200, r.text
    return token


async def _bencana_baru(db, *, level="darurat", lat=PADANG[0], lon=PADANG[1], radius=100.0) -> Bencana:
    row = Bencana(
        level=level,
        status="aktif",
        judul="Gempa uji",
        lat=lat,
        lon=lon,
        magnitudo=7.0,
        radius_terdampak_km=radius,
    )
    db.add(row)
    await db.commit()
    return row


@pytest.mark.asyncio
async def test_alert_aktif_bencana_di_wilayah_pengguna(client, db):
    token = await _daftar(client, "warga@contoh.id", "Warga", *PADANG)
    await _bencana_baru(db)

    r = await client.get("/api/v1/user/status", headers=_headers(token))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["alert_aktif"] is True
    assert data["status_bencana"]["level"] == "darurat"
    assert data["alert_alasan"]


@pytest.mark.asyncio
async def test_tanpa_bencana_tidak_ada_alert(client, db):
    token = await _daftar(client, "aman@contoh.id", "Aman", *PADANG)
    r = await client.get("/api/v1/user/status", headers=_headers(token))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["alert_aktif"] is False
    assert data["keluarga_terdampak"] == []


@pytest.mark.asyncio
async def test_alert_aktif_karena_anggota_keluarga_terdampak(client, db):
    pemilik = await _daftar(client, "pemilik@contoh.id", "Pemilik", *JOGJA)
    anggota = await _daftar(client, "saudara@contoh.id", "Saudara", *PADANG)

    r = await client.post(
        "/api/v1/user/keluarga", json={"nama": "Keluarga Uji", "interval_jam": 3}, headers=_headers(pemilik)
    )
    assert r.status_code == 201, r.text
    ws = r.json()
    kode = ws["kode_undangan"]

    r = await client.post("/api/v1/user/keluarga/gabung", json={"kode": kode}, headers=_headers(anggota))
    assert r.status_code == 200, r.text

    r = await client.post(
        "/api/v1/user/konsen", json={"jenis": "lokasi_keluarga", "disetujui": True}, headers=_headers(anggota)
    )
    assert r.status_code == 200, r.text

    r = await client.post(
        f"/api/v1/user/keluarga/{ws['id']}/lokasi",
        json={"lat": PADANG[0], "lon": PADANG[1], "sumber": "manual"},
        headers=_headers(anggota),
    )
    assert r.status_code in (200, 201), r.text

    await _bencana_baru(db)

    r = await client.get("/api/v1/user/status", headers=_headers(pemilik))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["alert_aktif"] is True
    assert "Saudara" in data["keluarga_terdampak"]
    assert "Saudara" in data["alert_alasan"]


@pytest.mark.asyncio
async def test_alert_aktif_walau_bencana_terbaru_di_tempat_lain(client, db):
    """An older active emergency near the user still alerts when a newer event is far away."""
    from datetime import UTC, datetime, timedelta

    token = await _daftar(client, "padang@contoh.id", "Padang", *PADANG)
    lama = await _bencana_baru(db)
    lama.mulai_pada = datetime.now(UTC) - timedelta(hours=2)
    await db.commit()
    baru = await _bencana_baru(db, level="biasa", lat=-2.5, lon=140.7, radius=50.0)
    baru.mulai_pada = datetime.now(UTC)
    await db.commit()

    r = await client.get("/api/v1/user/status", headers=_headers(token))
    assert r.status_code == 200, r.text
    assert r.json()["alert_aktif"] is True


async def _gempa(db, mag: float, lat: float, lon: float):
    from datetime import UTC, datetime

    from app.models.gempa import Gempa

    row = Gempa(sumber="uji", waktu_utc=datetime.now(UTC), lat=lat, lon=lon,
                kedalaman_km=10.0, magnitudo=mag, lokasi="uji")
    db.add(row)
    await db.commit()
    return row


@pytest.mark.asyncio
async def test_gempa_jauh_dan_susulan_kecil_tidak_menurunkan_bencana(db):
    from app.services.bencana import BencanaService

    svc = BencanaService(db)
    utama = await svc.evaluate_gempa(await _gempa(db, 7.2, *PADANG))
    assert utama is not None and utama.level == "darurat"

    # Gempa kecil di Papua bukan bagian bencana Padang.
    assert await svc.evaluate_gempa(await _gempa(db, 4.0, -2.5, 140.7)) is None
    # Susulan kecil di Padang tidak menurunkan level.
    susulan = await svc.evaluate_gempa(await _gempa(db, 4.5, -0.9, 100.4))
    assert susulan is not None and susulan.id == utama.id
    await db.refresh(utama)
    assert utama.level == "darurat" and utama.magnitudo == 7.2


@pytest.mark.asyncio
async def test_status_warga_memakai_bencana_terdekat(client, db):
    token = await _daftar(client, "padang@contoh.id", "Padang", *PADANG)
    await _bencana_baru(db, level="darurat")
    await _bencana_baru(db, level="waspada", lat=-2.5, lon=140.7, radius=30.0)

    r = await client.get("/api/v1/user/status", headers=_headers(token))
    assert r.status_code == 200, r.text
    assert r.json()["status_bencana"]["level"] == "darurat"


@pytest.mark.asyncio
async def test_gempa_lama_diabaikan_dan_waspada_berakhir_sendiri(db):
    from datetime import UTC, datetime, timedelta

    from app.services.bencana import BencanaService

    svc = BencanaService(db)
    lama = await _gempa(db, 7.2, *PADANG)
    lama.waktu_utc = datetime.now(UTC) - timedelta(days=3)
    assert await svc.evaluate_gempa(lama) is None
    assert lama.sudah_evaluasi is True

    waspada = await _bencana_baru(db, level="waspada", lat=-2.5, lon=140.7)
    waspada.mulai_pada = datetime.now(UTC) - timedelta(hours=30)
    darurat = await _bencana_baru(db, level="darurat")
    darurat.mulai_pada = datetime.now(UTC) - timedelta(hours=30)
    await db.commit()
    assert await svc.akhiri_kedaluwarsa() == 1
    await db.refresh(waspada)
    await db.refresh(darurat)
    assert waspada.status == "selesai" and darurat.status == "aktif"
