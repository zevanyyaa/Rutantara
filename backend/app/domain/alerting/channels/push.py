"""Kanal Web Push (VAPID, pywebpush)."""

from __future__ import annotations

import json

from app.config.logging_conf import get_logger
from app.config.settings import get_settings
from app.domain.alerting.channels.base import (
    AlertMessage,
    ChannelResult,
    DeliveryChannel,
    Recipient,
)

log = get_logger(__name__)


class WebPushChannel(DeliveryChannel):
    nama = "push"

    def __init__(self) -> None:
        self._s = get_settings()

    def is_configured(self) -> bool:
        return bool(self._s.vapid_public_key and self._s.vapid_private_key)

    async def send(self, recipient: Recipient, message: AlertMessage) -> ChannelResult:
        if not self.is_configured():
            return ChannelResult(berhasil=False, detail="VAPID belum dikonfigurasi")
        if not recipient.push_subscriptions:
            return ChannelResult(berhasil=False, detail="Tidak ada langganan push")
        try:
            from pywebpush import WebPushException, webpush
        except ImportError:
            return ChannelResult(berhasil=False, detail="pywebpush tidak tersedia")

        payload = json.dumps(
            {
                "title": message.judul,
                "body": message.isi,
                "level": message.level,
                "data": message.data,
            }
        )
        ok = 0
        errors: list[str] = []
        for sub in recipient.push_subscriptions:
            try:
                webpush(
                    subscription_info={
                        "endpoint": sub["endpoint"],
                        "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]},
                    },
                    data=payload,
                    vapid_private_key=self._s.vapid_private_key,
                    vapid_claims={"sub": self._s.vapid_subject},
                    timeout=10,
                )
                ok += 1
            except WebPushException as exc:
                errors.append(str(exc))
                log.warning("webpush_gagal", error=str(exc))
        if ok > 0:
            return ChannelResult(berhasil=True, detail=f"{ok} perangkat")
        return ChannelResult(berhasil=False, detail="; ".join(errors) or "gagal push", sementara=True)
