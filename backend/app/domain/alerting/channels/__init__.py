"""Kanal pengiriman alert."""

from app.domain.alerting.channels.base import (
    AlertMessage,
    ChannelResult,
    DeliveryChannel,
    Recipient,
)
from app.domain.alerting.channels.email import EmailChannel
from app.domain.alerting.channels.push import WebPushChannel
from app.domain.alerting.channels.stub import StubChannel

__all__ = [
    "AlertMessage",
    "ChannelResult",
    "DeliveryChannel",
    "Recipient",
    "EmailChannel",
    "WebPushChannel",
    "StubChannel",
]
