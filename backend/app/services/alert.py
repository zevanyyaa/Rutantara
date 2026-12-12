"""Layanan alert: estimasi penerima, kirim/jadwal/tarik, tracker delivery."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.constants import StatusAlert
from app.config.logging_conf import get_logger
from app.domain.alerting.channels import AlertMessage, Recipient
from app.domain.alerting.dispatcher import AlertDispatcher
from app.domain.alerting.targeting import build_targets
from app.domain.alerting.templates import render_template, with_disclaimer
from app.models.alert import Alert
from app.repositories.alert import AlertRepository
from app.repositories.bencana import BencanaRepository
from app.repositories.user import UserRepository

log = get_logger(__name__)


class AlertService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AlertRepository(session)
        self.users = UserRepository(session)
        self.bencana_repo = BencanaRepository(session)
        self.dispatcher = AlertDispatcher()

    async def _build_recipients_and_targets(
        self, bencana_id: str | None, target: dict | None
    ):
        users = await self.users.all_active()
        target = target or {}
        epic_lat = target.get("lat")
        epic_lon = target.get("lon")
        radius = float(target.get("radius_km", 100))
        potensi_tsunami = bool(target.get("potensi_tsunami", False))
        wilayah = target.get("wilayah")

        if bencana_id:
            bencana = await self.bencana_repo.get(bencana_id)
            if bencana:
                epic_lat = bencana.lat if epic_lat is None else epic_lat
                epic_lon = bencana.lon if epic_lon is None else epic_lon
                radius = bencana.radius_terdampak_km
                potensi_tsunami = potensi_tsunami or bencana.potensi_tsunami
                wilayah = wilayah or bencana.wilayah

        user_dicts = [
            {
                "user_id": u.id,
                "lat": u.lat,
                "lon": u.lon,
                "is_pesisir": u.is_pesisir,
                "wilayah": u.wilayah_tugas,
            }
            for u in users
        ]
        targeting = build_targets(
            user_dicts, epic_lat, epic_lon, radius, potensi_tsunami, wilayah
        )
        return targeting, users

    async def estimasi_penerima(
        self, bencana_id: str | None, target: dict | None
    ) -> dict:
        targeting, _ = await self._build_recipients_and_targets(bencana_id, target)
        return {
            "total": targeting.total,
            "pesisir": targeting.pesisir,
            "per_kanal": {"push": targeting.total, "email": targeting.total},
        }

    async def _recipient_objs(self, user_ids: list[str]) -> dict[str, Recipient]:
        emails = {u.id: u for u in await self.users.all_active()}
        out: dict[str, Recipient] = {}
        for uid in user_ids:
            u = emails.get(uid)
            if not u:
                continue
            subs = await self.users.get_push_subs(uid)
            out[uid] = Recipient(
                user_id=uid,
                email=u.email if u.email_terverifikasi else None,
                push_subscriptions=[
                    {"endpoint": s.endpoint, "p256dh": s.p256dh, "auth": s.auth} for s in subs
                ],
                telepon=u.telepon,
            )
        return out

    async def kirim(self, alert: Alert, oleh: str | None = None) -> dict:
        """Kirim alert sekarang (atau tandai terjadwal)."""
        if alert.status == StatusAlert.TERJADWAL.value and alert.terjadwal_pada:
            if alert.terjadwal_pada.replace(tzinfo=UTC) > datetime.now(UTC):
                return {"status": "terjadwal"}

        targeting, _ = await self._build_recipients_and_targets(
            alert.bencana_id, alert.target
        )
        alert.status = StatusAlert.MENGIRIM.value
        alert.jumlah_penerima = targeting.total
        await self.session.commit()

        recipients_map = await self._recipient_objs([t.user_id for t in targeting.penerima])
        kanal = [k.strip() for k in alert.kanal.split(",") if k.strip()]
        msg = AlertMessage(
            subjek=alert.judul,
            judul=alert.judul,
            isi=with_disclaimer(alert.isi),
            level=alert.level,
            data={"alert_id": alert.id, "bencana_id": alert.bencana_id},
        )
        result = await self.dispatcher.dispatch(
            list(recipients_map.values()),
            msg,
            kanal,
            alert_key=alert.id,
            throttle_key=f"alert:{alert.bencana_id}:{alert.level}",
        )

        # catat delivery
        for rec in result.records:
            await self.repo.add_delivery(
                alert_id=alert.id,
                user_id=rec.user_id,
                kanal=rec.kanal,
                status="terkirim" if rec.berhasil else "gagal",
                percobaan=rec.percobaan,
                error=rec.detail,
                terkirim_pada=datetime.now(UTC) if rec.berhasil else None,
            )
        alert.status = StatusAlert.TERKIRIM.value
        alert.terkirim_pada = datetime.now(UTC)
        await self.session.commit()
        return {
            "status": alert.status,
            "terkirim": result.terkirim,
            "gagal": result.gagal,
            "dilewati": result.dilewati,
        }

    async def tarik(self, alert_id: str, oleh: str | None = None) -> Alert:
        from app.core.exceptions import NotFoundError

        alert = await self.repo.get(alert_id)
        if alert is None:
            raise NotFoundError("Alert tidak ditemukan")
        alert.status = StatusAlert.DITARIK.value
        alert.ditarik_pada = datetime.now(UTC)
        await self.session.commit()
        return alert

    async def delivery_tracker(self, alert_id: str) -> dict:
        return await self.repo.delivery_stats(alert_id)

    def render_from_bencana(self, bencana, jarak_km: float | None = None) -> tuple[str, str]:
        tmpl = render_template(
            level=bencana.level,
            lokasi=None,
            magnitudo=bencana.magnitudo,
            jarak_km=jarak_km,
            potensi_tsunami=bencana.potensi_tsunami,
            wilayah=bencana.wilayah,
        )
        return tmpl.subjek, tmpl.isi
