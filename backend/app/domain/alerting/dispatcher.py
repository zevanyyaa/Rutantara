"""Dispatcher alert: throttle, dedupe, eskalasi, lacak delivery."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.config.logging_conf import get_logger
from app.domain.alerting.channels import AlertMessage, Recipient
from app.domain.alerting.channels.base import ChannelResult
from app.domain.alerting.dedupe import dedup_token, is_duplicate
from app.domain.alerting.escalation import build_channels, escalate_send
from app.domain.alerting.throttle import should_throttle

log = get_logger(__name__)


@dataclass
class DeliveryRecord:
    user_id: str
    kanal: str
    berhasil: bool
    detail: str | None = None
    percobaan: int = 1


@dataclass
class DispatchResult:
    terkirim: int = 0
    gagal: int = 0
    dilewati: int = 0
    records: list[DeliveryRecord] = field(default_factory=list)


class AlertDispatcher:
    def __init__(self) -> None:
        self.channels = build_channels()

    async def dispatch(
        self,
        recipients: list[Recipient],
        message: AlertMessage,
        kanal: list[str],
        alert_key: str,
        throttle_key: str | None = None,
    ) -> DispatchResult:
        result = DispatchResult()
        if throttle_key and should_throttle(throttle_key):
            result.dilewati = len(recipients)
            log.info("alert_throttled", key=throttle_key)
            return result

        for rcpt in recipients:
            token = dedup_token(rcpt.user_id, alert_key, "any")
            if is_duplicate(token):
                result.dilewati += 1
                continue
            hasil = await escalate_send(rcpt, message, kanal, self.channels)
            if not hasil:
                result.dilewati += 1
                continue
            # ambil kanal yang berhasil atau yang terakhir dicoba
            berhasil_kanal = next((k for k, r in hasil if r.berhasil), None)
            if berhasil_kanal:
                result.terkirim += 1
                result.records.append(
                    DeliveryRecord(user_id=rcpt.user_id, kanal=berhasil_kanal, berhasil=True)
                )
            else:
                result.gagal += 1
                last_kanal, last_res = hasil[-1]
                result.records.append(
                    DeliveryRecord(
                        user_id=rcpt.user_id,
                        kanal=last_kanal,
                        berhasil=False,
                        detail=last_res.detail,
                    )
                )
        log.info(
            "alert_dispatched",
            terkirim=result.terkirim,
            gagal=result.gagal,
            dilewati=result.dilewati,
        )
        return result


async def deliver_one(
    recipient: Recipient, message: AlertMessage, kanal: list[str]
) -> list[tuple[str, ChannelResult]]:
    return await escalate_send(recipient, message, kanal)
