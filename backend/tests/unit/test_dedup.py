"""Test deduplikasi lintas sumber."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.ingestion.dedup import dedup_events
from app.ingestion.normalize import NormalizedEvent


def _ev(sumber, offset_s=0, lat=0.5, lon=99.5, mag=5.0):
    return NormalizedEvent(
        sumber=sumber, sumber_event_id=f"{sumber}-1",
        waktu_utc=datetime(2024, 1, 1, tzinfo=UTC) + timedelta(seconds=offset_s),
        lat=lat, lon=lon, kedalaman_km=30, magnitudo=mag,
        tipe_mag="ml", agensi=sumber, lokasi="Mentawai, Indonesia",
    )


def test_merge_same_event_keeps_higher_priority_historical():
    # USGS > EMSC (historis)
    events = [_ev("EMSC"), _ev("USGS", offset_s=5)]
    result = dedup_events(events)
    assert len(result.kanonik) == 1
    assert result.kanonik[0].sumber == "USGS"


def test_isc_highest_priority_historical():
    events = [_ev("USGS"), _ev("EMSC"), _ev("ISC", offset_s=3)]
    result = dedup_events(events)
    assert len(result.kanonik) == 1
    assert result.kanonik[0].sumber == "ISC"


def test_realtime_bmkg_priority():
    bmkg = _ev("BMKG", lat=0.5, lon=99.5)
    bmkg.is_realtime = True
    emsc = _ev("EMSC")
    emsc.is_realtime = True
    result = dedup_events([emsc, bmkg])
    assert result.kanonik[0].sumber == "BMKG"


def test_different_events_not_merged():
    events = [_ev("USGS", lat=0.5, lon=99.5), _ev("USGS", lat=-6.2, lon=106.8)]
    result = dedup_events(events)
    assert len(result.kanonik) == 2


def test_time_beyond_tolerance_not_merged():
    events = [_ev("USGS", offset_s=0), _ev("EMSC", offset_s=120)]
    result = dedup_events(events)
    assert len(result.kanonik) == 2
