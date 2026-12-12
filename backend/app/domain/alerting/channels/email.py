"""Kanal email (SMTP)."""

from __future__ import annotations

import asyncio
import smtplib
from email.mime.text import MIMEText

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.domain.alerting.channels.base import (
    AlertMessage,
    ChannelResult,
    DeliveryChannel,
    Recipient,
)

log = get_logger(__name__)


class EmailChannel(DeliveryChannel):
    nama = "email"

    def __init__(self) -> None:
        self._s = get_settings()

    def is_configured(self) -> bool:
        return bool(self._s.smtp_host)

    def _send_sync(self, to: str, message: AlertMessage) -> None:
        msg = MIMEText(message.isi, "plain", "utf-8")
        msg["Subject"] = message.subjek
        msg["From"] = self._s.smtp_from
        msg["To"] = to
        with smtplib.SMTP(self._s.smtp_host, self._s.smtp_port, timeout=15) as server:
            if self._s.smtp_use_tls:
                server.starttls()
            if self._s.smtp_user:
                server.login(self._s.smtp_user, self._s.smtp_password)
            server.sendmail(self._s.smtp_from, [to], msg.as_string())

    async def send(self, recipient: Recipient, message: AlertMessage) -> ChannelResult:
        if not self.is_configured():
            return ChannelResult(berhasil=False, detail="SMTP belum dikonfigurasi")
        if not recipient.email:
            return ChannelResult(berhasil=False, detail="Email tidak tersedia")
        try:
            await asyncio.to_thread(self._send_sync, recipient.email, message)
            return ChannelResult(berhasil=True)
        except Exception as exc:  # noqa: BLE001
            log.warning("email_gagal", error=str(exc))
            return ChannelResult(berhasil=False, detail=str(exc), sementara=True)
