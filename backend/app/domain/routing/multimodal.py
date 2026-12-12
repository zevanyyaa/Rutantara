"""Peta mode transport ke profil OSRM."""

from __future__ import annotations

from app.config.constants import ModeTransport

PROFILE_MAP = {
    ModeTransport.CAR.value: "car",
    ModeTransport.FOOT.value: "foot",
    ModeTransport.BIKE.value: "bike",
}

SPEED_KMH = {
    ModeTransport.CAR.value: 40.0,
    ModeTransport.FOOT.value: 5.0,
    ModeTransport.BIKE.value: 15.0,
}


def osrm_profile(mode: str) -> str:
    return PROFILE_MAP.get(mode, "foot")


def is_valid_mode(mode: str) -> bool:
    return mode in PROFILE_MAP


def kecepatan_kmh(mode: str) -> float:
    return SPEED_KMH.get(mode, 5.0)
