"""Repository audit log."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        aksi: str,
        actor_id: str | None = None,
        actor_role: str | None = None,
        entitas: str | None = None,
        entitas_id: str | None = None,
        target_user_id: str | None = None,
        alasan: str | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
        detail: dict | None = None,
    ) -> AuditLog:
        log = AuditLog(
            actor_id=actor_id,
            actor_role=actor_role,
            aksi=aksi,
            entitas=entitas,
            entitas_id=entitas_id,
            target_user_id=target_user_id,
            alasan=alasan,
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
            detail=detail,
        )
        self.session.add(log)
        await self.session.flush()
        return log

    async def query(
        self,
        aksi: str | None = None,
        actor_id: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        page: int = 1,
        size: int = 50,
    ) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog)
        if aksi:
            stmt = stmt.where(AuditLog.aksi == aksi)
        if actor_id:
            stmt = stmt.where(AuditLog.actor_id == actor_id)
        if start:
            stmt = stmt.where(AuditLog.created_at >= start)
        if end:
            stmt = stmt.where(AuditLog.created_at <= end)
        total = await self.session.scalar(
            select(func.count()).select_from(stmt.subquery())
        ) or 0
        stmt = stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * size).limit(size)
        rows = (await self.session.scalars(stmt)).all()
        return list(rows), int(total)
