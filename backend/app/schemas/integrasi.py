"""Skema integrasi (API key & webhook)."""

from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl


class IntegrasiGempaQuery(BaseModel):
    start: str | None = None
    end: str | None = None
    min_mag: float | None = None
    wilayah: str | None = None
    size: int = 100


class WebhookIn(BaseModel):
    url: HttpUrl
    event: str = Field(default="gempa.baru", min_length=1, max_length=64)
    secret: str | None = Field(default=None, max_length=128)


class WebhookOut(BaseModel):
    id: int
    url: str
    event: str
    is_aktif: bool
