"""Test fitur family control (workspace keluarga + lokasi berkala)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.models.bencana import Bencana

PASSWORD = "rahasia123"


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _user(client, email: str, nama: str, telepon: str | None = None) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nama": nama, "telepon": telepon},
    )
    assert r.status_code == 201, r.text
    r = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


async def _workspace(client, token: str, nama: str = "Keluarga Uji") -> dict:
    r = await client.post(
        "/api/v1/user/keluarga", json={"nama": nama, "interval_jam": 3}, headers=_headers(token)
    )
    assert r.status_code == 201, r.text
    return r.json()


async def _setuju_lokasi(client, token: str) -> None:
    r = await client.post(
        "/api/v1/user/konsen",
        json={"jenis": "lokasi_keluarga", "disetujui": True},
        headers=_headers(token),
    )
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_buat_gabung_dan_bagikan_lokasi(client):
    owner = await _user(client, "owner@contoh.id", "Budi")
    anggota = await _user(client, "anggota@contoh.id", "Sari")

    ws = await _workspace(client, owner)
    assert ws["peran_saya"] == "owner"
    assert ws["jumlah_anggota"] == 1
    kode = ws["kode_undangan"]

    r = await client.post(
        "/api/v1/user/keluarga/gabung", json={"kode": kode}, headers=_headers(anggota)
    )
    assert r.status_code == 200, r.text
    detail = r.json()
    assert detail["jumlah_anggota"] == 2
    assert detail["peran_saya"] == "anggota"

    r = await client.get("/api/v1/user/keluarga", headers=_headers(anggota))
    assert r.status_code == 200
    assert len(r.json()) == 1

    # Tanpa konsen, berbagi lokasi ditolak.
    r = await client.post(
        f"/api/v1/user/keluarga/{ws['id']}/lokasi",
        json={"lat": -6.2, "lon": 106.8, "sumber": "manual"},
        headers=_headers(anggota),
    )
    assert r.status_code == 403

    await _setuju_lokasi(client, anggota)
    r = await client.post(
        f"/api/v1/user/keluarga/{ws['id']}/lokasi",
        json={"lat": -6.2, "lon": 106.8, "akurasi_m": 25, "sumber": "terjadwal"},
        headers=_headers(anggota),
    )
    assert r.status_code == 200, r.text
    lok = r.json()
    assert lok["aktif"] is True
    assert lok["bencana"]["ada"] is False

    r = await client.get(f"/api/v1/user/keluarga/{ws['id']}", headers=_headers(owner))
    assert r.status_code == 200
    anggota_out = next(a for a in r.json()["anggota"] if a["nama"] == "Sari")
    assert anggota_out["lokasi"]["lat"] == -6.2
    assert r.json()["terakhir_diperbarui"] is not None


@pytest.mark.asyncio
async def test_status_bencana_terdeteksi(client, db):
    owner = await _user(client, "owner2@contoh.id", "Budi")
    ws = await _workspace(client, owner)
    await _setuju_lokasi(client, owner)
    r = await client.post(
        f"/api/v1/user/keluarga/{ws['id']}/lokasi",
        json={"lat": -6.2, "lon": 106.8},
        headers=_headers(owner),
    )
    assert r.status_code == 200, r.text

    bencana = Bencana(
        level="darurat",
        status="aktif",
        judul="Gempa uji",
        lat=-6.21,
        lon=106.81,
        magnitudo=6.5,
        radius_terdampak_km=100.0,
        mulai_pada=datetime.now(UTC),
    )
    db.add(bencana)
    await db.commit()

    r = await client.get(f"/api/v1/user/keluarga/{ws['id']}", headers=_headers(owner))
    assert r.status_code == 200, r.text
    detail = r.json()
    lok = detail["anggota"][0]["lokasi"]
    assert lok["bencana"]["ada"] is True
    assert lok["bencana"]["level"] == "darurat"
    assert lok["bencana"]["judul"] == "Gempa uji"
    assert detail["jumlah_terdampak"] == 1
    assert detail["jumlah_waspada"] == 0
    assert detail["jumlah_tanpa_kabar"] == 0


@pytest.mark.asyncio
async def test_pengaturan_dan_kelola_anggota(client):
    owner = await _user(client, "owner3@contoh.id", "Budi")
    anggota = await _user(client, "anggota3@contoh.id", "Sari")
    ketiga = await _user(client, "ketiga3@contoh.id", "Andi")
    ws = await _workspace(client, owner)

    r = await client.post(
        "/api/v1/user/keluarga/gabung", json={"kode": ws["kode_undangan"]},
        headers=_headers(anggota),
    )
    assert r.status_code == 200

    # Anggota tidak boleh ubah pengaturan.
    r = await client.put(
        f"/api/v1/user/keluarga/{ws['id']}", json={"interval_jam": 6},
        headers=_headers(anggota),
    )
    assert r.status_code == 403

    # Owner ubah interval.
    r = await client.put(
        f"/api/v1/user/keluarga/{ws['id']}",
        json={"interval_jam": 6, "berbagi_otomatis": False},
        headers=_headers(owner),
    )
    assert r.status_code == 200, r.text
    assert r.json()["interval_jam"] == 6
    assert r.json()["berbagi_otomatis"] is False

    # Anggota tidak boleh menambah anggota.
    r = await client.post(
        f"/api/v1/user/keluarga/{ws['id']}/anggota",
        json={"email": "ketiga3@contoh.id"},
        headers=_headers(anggota),
    )
    assert r.status_code == 403

    # Owner menambah anggota lewat email.
    r = await client.post(
        f"/api/v1/user/keluarga/{ws['id']}/anggota",
        json={"email": "ketiga3@contoh.id"},
        headers=_headers(owner),
    )
    assert r.status_code == 200, r.text
    assert r.json()["jumlah_anggota"] == 3
    assert r.json()["jumlah_tanpa_kabar"] == 3

    # Anggota ketiga keluar sendiri.
    detail = r.json()
    andi = next(a for a in detail["anggota"] if a["nama"] == "Andi")
    r = await client.delete(
        f"/api/v1/user/keluarga/{ws['id']}/anggota/{andi['id']}",
        headers=_headers(ketiga),
    )
    assert r.status_code == 204, r.text

    r = await client.get(f"/api/v1/user/keluarga/{ws['id']}", headers=_headers(owner))
    assert r.json()["jumlah_anggota"] == 2


@pytest.mark.asyncio
async def test_hentikan_berbagi_lokasi(client):
    owner = await _user(client, "owner4@contoh.id", "Budi")
    ws = await _workspace(client, owner)
    await _setuju_lokasi(client, owner)

    r = await client.post(
        f"/api/v1/user/keluarga/{ws['id']}/lokasi",
        json={"lat": -6.2, "lon": 106.8},
        headers=_headers(owner),
    )
    assert r.status_code == 200

    r = await client.delete(
        f"/api/v1/user/keluarga/{ws['id']}/lokasi", headers=_headers(owner)
    )
    assert r.status_code == 204

    r = await client.get(f"/api/v1/user/keluarga/{ws['id']}", headers=_headers(owner))
    assert r.status_code == 200
    assert r.json()["anggota"][0]["lokasi"]["aktif"] is False


@pytest.mark.asyncio
async def test_kode_undangan_salah(client):
    user = await _user(client, "salah@contoh.id", "Budi")
    r = await client.post(
        "/api/v1/user/keluarga/gabung", json={"kode": "TIDAKADA"},
        headers=_headers(user),
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_reset_password_tanpa_smtp_jujur(client):
    r = await client.post("/api/v1/auth/reset", json={"email": "siapa@contoh.id"})
    assert r.status_code == 503, r.text
