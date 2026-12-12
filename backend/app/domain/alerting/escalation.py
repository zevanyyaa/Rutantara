"""Eskalasi kanal berlapis: push -> email -> sms/wa/telegram (stub).

Jika kanal sebelumnya gagal, coba kanal berikutnya.
"""

from __future__ import annotations

from app.domain.alerting.channels import (
    AlertMessage,
    ChannelResult,
    DeliveryChannel,
    EmailChannel,
    Recipient,
    StubChannel,
    WebPushChannel,
)

ORDER = ["push", "email", "sms", "whatsapp", "telegram"]


def build_channels() -> dict[str, DeliveryChannel]:
    return {
        "push": WebPushChannel(),
        "email": EmailChannel(),
        "sms": StubChannel("sms"),
        "whatsapp": StubChannel("whatsapp"),
        "telegram": StubChannel("telegram"),
    }


async def escalate_send(
    recipient: Recipient,
    message: AlertMessage,
    kanal_diminta: list[str],
    channels: dict[str, DeliveryChannel] | None = None,
) -> list[tuple[str, ChannelResult]]:
    """Coba kanal sesuai urutan eskalasi sampai satu berhasil."""
    channels = channels or build_channels()
    hasil: list[tuple[str, ChannelResult]] = []
    for nama in ORDER:
        if nama not in kanal_diminta and nama not in ("push", "email"):
            continue
        channel = channels.get(nama)
        if channel is None:
            continue
        if not channel.is_configured():
            hasil.append((nama, ChannelResult(berhasil=False, detail="tidak dikonfigurasi")))
            continue
        res = await channel.send(recipient, message)
        hasil.append((nama, res))
        if res.berhasil:
            break
    return hasil
