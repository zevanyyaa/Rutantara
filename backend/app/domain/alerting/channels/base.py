"""Base kanal alert."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class AlertMessage:
    subjek: str
    judul: str
    isi: str
    level: str
    data: dict = field(default_factory=dict)


@dataclass
class ChannelResult:
    berhasil: bool
    detail: str | None = None
    sementara: bool = False  # True = bisa dicoba ulang


@dataclass
class Recipient:
    user_id: str
    email: str | None = None
    push_subscriptions: list[dict] = field(default_factory=list)
    telepon: str | None = None


class DeliveryChannel(ABC):
    nama: str = "base"

    @abstractmethod
    async def send(self, recipient: Recipient, message: AlertMessage) -> ChannelResult:
        raise NotImplementedError

    def is_configured(self) -> bool:
        return True
