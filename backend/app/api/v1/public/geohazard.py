"""Public, read-only geohazard gateway. All upstream URLs are server allowlisted."""
from functools import lru_cache
from collections import OrderedDict
from datetime import date
from time import monotonic
from typing import Literal

from fastapi import APIRouter, HTTPException, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.config.settings import get_settings
from app.domain.geohazard.service import GeoService, FeedError

# Limit direct access per client and globally per process. A deployment behind a
# proxy must configure trusted forwarded IPs and a shared edge rate limiter.
_buckets = OrderedDict()
_global = [0.0, 240.0]


def _consume(bucket, rate, burst, now):
    tokens = min(burst, bucket[1] + max(0, now-bucket[0])*rate)
    bucket[:] = [now, tokens]
    if tokens < 1:
        return False
    bucket[1] -= 1
    return True


async def guard(request: Request):
    now = monotonic()
    key = request.client.host if request.client else 'unknown'
    bucket = _buckets.setdefault(key, [now, 90.0])
    _buckets.move_to_end(key)
    while len(_buckets) > 2048:
        _buckets.popitem(last=False)
    if not _consume(bucket, 2.0, 90.0, now) or not _consume(_global, 10.0, 240.0, now):
        raise HTTPException(429, 'Batas akses gateway tercapai.', headers={'Retry-After':'30'})


router = APIRouter(prefix='/geohazard', tags=['geohazard'], dependencies=[Depends(guard)])


@lru_cache
def service():
    return GeoService(get_settings())


def upstream_error(e):
    return HTTPException(503 if e.state != 'not_configured' else 404, e.message)


@router.get('/dashboard')
async def dashboard():
    return await service().dashboard()


@router.get('/magma/archive/{kind}')
async def magma_archive(
    kind: Literal['earthquake', 'landslide', 'volcano'],
    start: date | None = None, end: date | None = None,
    q: str = Query('', max_length=120),
    limit: int = Query(12, ge=1, le=60),
    offset: int = Query(0, ge=0, le=1_000_000),
):
    if start and end and start > end:
        raise HTTPException(422, 'Tanggal akhir harus sesudah tanggal mulai.')
    try:
        return await service().magma_archive(kind, start.isoformat() if start else None,
                                             end.isoformat() if end else None, q.strip(), limit, offset)
    except FeedError as e:
        raise upstream_error(e) from None


@router.get('/cap/{key:path}')
async def cap_detail(key: str):
    try:
        return await service().cap_notice(key)
    except FeedError as e:
        raise upstream_error(e) from None


class Location(BaseModel):
    lat: float = Field(ge=-11.5, le=6.5, allow_inf_nan=False)
    lon: float = Field(ge=94.5, le=141.5, allow_inf_nan=False)


@router.post('/lookup')
async def lookup(location: Location):
    try:
        result = await service().lookup(location.lat, location.lon)
        return {'source':'PVMBG / MAGMA','data':result,'message':'Hasil sesuai layer dan cakupan resmi; kosong bukan berarti aman.'}
    except FeedError as e:
        raise upstream_error(e) from None
    except (ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(502, 'Format geospatial MAGMA tidak sesuai mapping.') from None


@router.get('/wms/{layer}/{z}/{x}/{y}.png')
async def tile(layer: str, z: int, x: int, y: int):
    try:
        raw = await service().tile(layer,z,x,y)
        return Response(raw, media_type='image/png',headers={'Cache-Control':'public, max-age=300'})
    except FeedError as e:
        raise upstream_error(e) from None


@router.get('/shakemap/{name}')
async def shakemap(name: str):
    try:
        raw = await service().shakemap(name)
        return Response(raw, media_type='image/jpeg',headers={'Cache-Control':'public, max-age=600'})
    except FeedError as e:
        raise upstream_error(e) from None


@router.get('/seismic/media/{media_id}')
async def seismic_media(media_id: str):
    try:
        raw, ct = await service().seismic_image(media_id)
        return Response(raw, media_type=ct,headers={'Cache-Control':'public, max-age=60'})
    except FeedError as e:
        raise upstream_error(e) from None


@router.get('/compare')
async def compare_catalogs():
    return await service().comparison()


@router.get('/cache/status')
async def cache_status():
    return await service().cache_status()


@router.get('/stations')
async def stations():
    return await service().stations()


@router.get('/usgs/detail/{event_id}')
async def usgs_detail(event_id: str):
    try:
        return await service().usgs_detail(event_id)
    except FeedError as e:
        raise upstream_error(e) from None
