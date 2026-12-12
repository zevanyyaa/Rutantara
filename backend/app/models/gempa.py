"""Model gempa (event kanonik setelah normalisasi & deduplikasi)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, new_uuid


class Gempa(Base, TimestampMixin):
    """Event gempa kanonik."""

    __tablename__ = "gempa"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    sumber: Mapped[str] = mapped_column(String(16), index=True)
    sumber_event_id: Mapped[str | None] = mapped_column(String(128))

    waktu_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    kedalaman_km: Mapped[float | None] = mapped_column(Float)
    magnitudo: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    tipe_mag: Mapped[str | None] = mapped_column(String(16))
    agensi: Mapped[str | None] = mapped_column(String(64))
    lokasi: Mapped[str | None] = mapped_column(Text)
    wilayah: Mapped[str | None] = mapped_column(String(48), index=True)

    # Khusus BMKG
    potensi_tsunami: Mapped[str | None] = mapped_column(String(128))
    dirasakan: Mapped[str | None] = mapped_column(Text)

    # Status internal
    diperbarui_pada: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    is_realtime: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    sudah_evaluasi: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    # Geometri (lon/lat) disimpan di lat & lon; PostGIS point opsional.
    geom_lat: Mapped[float | None] = mapped_column(Float)
    geom_lon: Mapped[float | None] = mapped_column(Float)

    meta: Mapped[dict | None] = mapped_column(JSON)

    __table_args__ = (
        Index("ix_gempa_waktu_mag", "waktu_utc", "magnitudo"),
        Index("ix_gempa_latlon", "lat", "lon"),
    )

    @property
    def coordinates(self) -> tuple[float, float]:
        return (self.lat, self.lon)
