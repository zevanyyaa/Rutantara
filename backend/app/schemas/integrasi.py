"""Skema integrasi (API key & webhook)."""

from __future__ import annotations

from pydantic import BaseModel


class IntegrasiGempaQuery(BaseModel):
    start: str | None = None
    end: str | None = None
    min_mag: float | None = None
    wilayah: str | None = None
    size: int = 100


class WebhookIn(BaseModel):
    url: str
    event: str = "gempa.baru"
    secret: str | None = None


class WebhookOut(BaseModel):
    id: int
    url: str
    event: str
    is_aktif: bool
