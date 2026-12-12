"""Kanal kosong (interface siap diisi provider SMS/WhatsApp/Telegram)."""

from __future__ import annotations

from app.config.logging_conf import get_logger
from app.domain.alerting.channels.base import (
    AlertMessage,
    ChannelResult,
    DeliveryChannel,
    Recipient,
)

log = get_logger(__name__)


class StubChannel(DeliveryChannel):
    """Kerangka kanal yang belum disambungkan ke provider.

    Implementasi nyata (kredensial provider) ditambahkan kemudian tanpa
    mengubah interface dispatcher.
    """

    def __init__(self, nama: str) -> None:
        self.nama = nama

    def is_configured(self) -> bool:
        return False

    async def send(self, recipient: Recipient, message: AlertMessage) -> ChannelResult:
        log.info("stub_channel_dipanggil", kanal=self.nama, user=recipient.user_id)
        return ChannelResult(
            berhasil=False,
            detail=f"Kanal '{self.nama}' belum tersambung ke provider",
        )
