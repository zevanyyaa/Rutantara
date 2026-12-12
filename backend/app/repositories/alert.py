"""Repository alert & delivery."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert, AlertDelivery


class AlertRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, **kwargs) -> Alert:
        alert = Alert(**kwargs)
        self.session.add(alert)
        await self.session.flush()
        return alert

    async def get(self, alert_id: str) -> Alert | None:
        return await self.session.get(Alert, alert_id)

    async def update(self, alert: Alert, **fields) -> Alert:
        for k, v in fields.items():
            if v is not None and hasattr(alert, k):
                setattr(alert, k, v)
        await self.session.flush()
        return alert

    async def add_delivery(self, **kwargs) -> AlertDelivery:
        d = AlertDelivery(**kwargs)
        self.session.add(d)
        await self.session.flush()
        return d

    async def deliveries(self, alert_id: str) -> list[AlertDelivery]:
        rows = await self.session.scalars(
            select(AlertDelivery)
            .where(AlertDelivery.alert_id == alert_id)
            .order_by(AlertDelivery.created_at.desc())
        )
        return list(rows)

    async def delivery_stats(self, alert_id: str) -> dict:
        rows = (
            await self.session.execute(
                select(AlertDelivery.status, func.count())
                .where(AlertDelivery.alert_id == alert_id)
                .group_by(AlertDelivery.status)
            )
        ).all()
        return {status: count for status, count in rows}

    async def list_alerts(self, status: str | None = None, limit: int = 100) -> list[Alert]:
        stmt = select(Alert)
        if status:
            stmt = stmt.where(Alert.status == status)
        stmt = stmt.order_by(Alert.created_at.desc()).limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def pending_scheduled(self) -> list[Alert]:
        from datetime import UTC, datetime

        now = datetime.now(UTC)
        return list(
            (
                await self.session.scalars(
                    select(Alert).where(
                        Alert.status == "terjadwal",
                        Alert.terjadwal_pada.is_not(None),
                        Alert.terjadwal_pada <= now,
                    )
                )
            ).all()
        )
