"""Seed data demo."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import Role
from app.core.security import hash_password
from app.models.geo import TitikAman
from app.models.organisasi import Instansi
from app.models.pengaturan import Pengaturan
from app.models.user import User


async def seed_demo(session: AsyncSession) -> None:
    # Instansi
    instansi_defs = [
        {"nama": "BNPB", "jenis": "pemerintah", "wilayah": None, "kontak": "info@bnpb.go.id"},
        {"nama": "BMKG", "jenis": "pemerintah", "wilayah": None, "kontak": "info@bmkg.go.id"},
        {"nama": "BPBD Sumatra", "jenis": "pemerintah", "wilayah": "Sumatra"},
        {"nama": "BPBD Jawa", "jenis": "pemerintah", "wilayah": "Jawa"},
        {"nama": "Tim Relawan Nusantara", "jenis": "relawan", "wilayah": None},
    ]
    for d in instansi_defs:
        exists = await session.scalar(select(Instansi).where(Instansi.nama == d["nama"]))
        if not exists:
            session.add(Instansi(**d))

    # Titik aman contoh
    titik_defs = [
        {"nama": "Titik Kumpul Banda Aceh", "jenis": "titik_kumpul", "lat": 5.55, "lon": 95.32,
         "elevasi_m": 5, "kapasitas": 800, "wilayah": "Sumatra"},
        {"nama": "Shelter Bukit Tinggi", "jenis": "shelter", "lat": -0.94, "lon": 100.36,
         "elevasi_m": 40, "kapasitas": 1200, "wilayah": "Sumatra"},
        {"nama": "RS Umum Jakarta", "jenis": "rumah_sakit", "lat": -6.20, "lon": 106.85,
         "elevasi_m": 8, "kapasitas": 500, "wilayah": "Jawa"},
        {"nama": "Tanah Tinggi Palu", "jenis": "tanah_tinggi", "lat": -0.90, "lon": 119.85,
         "elevasi_m": 60, "kapasitas": 2000, "wilayah": "Sulawesi"},
        {"nama": "Shelter Mataram", "jenis": "shelter", "lat": -8.59, "lon": 116.12,
         "elevasi_m": 30, "kapasitas": 900, "wilayah": "Bali-Nusa Tenggara"},
        {"nama": "Titik Kumpul Ambon", "jenis": "titik_kumpul", "lat": -3.70, "lon": 128.18,
         "elevasi_m": 15, "kapasitas": 700, "wilayah": "Maluku"},
        {"nama": "Shelter Jayapura", "jenis": "shelter", "lat": -2.53, "lon": 140.72,
         "elevasi_m": 25, "kapasitas": 1000, "wilayah": "Papua"},
    ]
    for d in titik_defs:
        exists = await session.scalar(select(TitikAman).where(TitikAman.nama == d["nama"]))
        if not exists:
            session.add(TitikAman(**d, sumber="demo"))

    # Pengaturan default
    settings_defs = [
        ("level_thresholds", {
            "besar_mag": 6.0, "darurat_mag": 7.0, "besar_depth_km": 70.0,
            "darurat_shallow_km": 50.0, "darurat_near_coast_km": 100.0,
        }, "Ambang klasifikasi level bencana"),
        ("alert_radius_km", {"default": 100.0}, "Radius terdampak default alert"),
        ("retensi_lokasi_jam", {"jam": 24}, "Retensi lokasi live (jam)"),
    ]
    for key, value, desc in settings_defs:
        exists = await session.scalar(select(Pengaturan).where(Pengaturan.key == key))
        if not exists:
            session.add(Pengaturan(key=key, value=value, deskripsi=desc))

    # User contoh (warga & petugas)
    demo_users = [
        {"email": "warga@demo.rutantara.id", "nama": "Warga Demo", "role": Role.WARGA.value},
        {"email": "petugas@demo.rutantara.id", "nama": "Petugas Demo", "role": Role.PETUGAS.value},
    ]
    for d in demo_users:
        exists = await session.scalar(select(User).where(User.email == d["email"]))
        if not exists:
            u = User(
                email=d["email"], nama=d["nama"], role=d["role"],
                password_hash=hash_password("Demo12345"),
                email_terverifikasi=True, lat=-6.2, lon=106.8, wilayah_tugas=None,
            )
            session.add(u)

    await session.commit()
