"""Federated public feeds, bounded IO and stale-on-error cache.
No credentials or upstream private payload are ever returned to clients.
"""
from __future__ import annotations

import asyncio
import base64
import json
import hashlib
import logging
import math
import os
import re
import sqlite3
import tempfile
import time
from collections import OrderedDict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from . import normalize as n
from . import observatory as obs
from .cache import DiskCache
from .magma_store import MagmaStore
from . import pvmbg_web as pw

UTC = timezone.utc
USGS_QUERY = 'https://earthquake.usgs.gov/fdsnws/event/1/query'
DOMAINS = {'earthquake': 'magma_earthquake', 'landslide': 'magma_landslide', 'seismic': 'magma_seismic',
           'volcano': 'magma_volcano', 'summary': 'magma_summary'}
MAGMA_CATALOGS = {
    'earthquake': '/data/api/v2/earthquake-tsunami',
    'landslide': '/data/api/v2/ground-movement',
    'volcano': '/data/api/v2/volcano/var',
}
MAGMA_INTERVALS = {'earthquake': 1800, 'landslide': 3600, 'seismic': 900, 'volcano': 1800, 'summary': 3600}
LOGIN_PATH = '/data/api/login/stakeholder'
LOGIN_WINDOW = 3600


class _HideStakeholderURL(logging.Filter):
    def filter(self, record):
        return LOGIN_PATH not in record.getMessage()


logging.getLogger('httpx').addFilter(_HideStakeholderURL())


class FeedError(Exception):
    def __init__(self, state, message, status=None, retry_after=None):
        super().__init__(message)
        self.state = state
        self.message = message
        self.status = status
        self.retry_after = retry_after


def official_path(path):
    if not isinstance(path, str) or not path.startswith('/data/api/') or len(path) > 500 or not re.fullmatch(r'/[A-Za-z0-9_./-]+', path) or any(p in ('.','..') for p in path.split('/')) or '//' in path:
        raise FeedError('not_configured', 'Path MAGMA harus path resmi /data/api/... tanpa query atau URL eksternal.')
    return 'https://'+n.MAGMA_HOST+path


class GeoService:
    def __init__(self, settings, transport=None):
        self.s = settings
        self.transport = transport  # dependency injection for tests
        self.entries = OrderedDict()
        self.locks = {}
        self.token_lock = asyncio.Lock()
        self.token = None
        self.token_until = 0.0
        self.login_state = "login_configured"
        self.io = asyncio.Semaphore(8)
        self.config, self.config_error = self.read_config()
        self.auth_cache = Path(self.s.data_dir) / "cache" / "magma-auth.json"
        self.disk = DiskCache(Path(self.s.data_dir)/'cache'/'geohazard_v4.sqlite3', getattr(self.s,'geohazard_cache_max_mb',32)*1024*1024) if getattr(self.s,'geohazard_cache_enabled',True) else None
        self.magma_store = MagmaStore(Path(self.s.data_dir) / 'magma.sqlite3')
        self.metrics = dict(memory_hits=0, disk_hits=0, upstream_success=0, upstream_failure=0, stale_served=0, disk_write_failure=0)

    def disk_key(self, key):
        # Approved public mapping + account identity. Token rotation retains snapshots,
        # mapping/approval changes cannot reuse older content from another configuration.
        if key.startswith('magma:'):
            endpoints = self.config.get('endpoints', {})
            if isinstance(endpoints, dict):
                endpoints = {name: {k: v for k, v in spec.items() if k != 'sync_interval_seconds'}
                             if isinstance(spec, dict) else spec for name, spec in endpoints.items()}
            raw = json.dumps([self.s.magma_app_id,endpoints], sort_keys=True)
            return 'v4:'+hashlib.sha256(raw.encode()).hexdigest()+':'+key
        return 'v4:'+key

    async def cache_status(self):
        disk = await asyncio.to_thread(self.disk.stats) if self.disk else {'state':'disabled'}
        return dict(persistent=disk, memory_entries=len(self.entries), counters=dict(self.metrics), scope='per process; disk quota is normalized JSON payload size')

    def token_status(self):
        direct = self.s.magma_bearer_token.get_secret_value().strip()
        data = {'mode':'direct' if direct else 'login' if isinstance(self.config.get('login'),dict) and self.config['login'].get('path') else 'not_configured', 'jwt_expires_at':None, 'issuer_expired_at':None,'state':'unknown'}
        if not direct:
            data['state']='not_configured' if data['mode']=='not_configured' else self.login_state
            return data
        # Unverified claims are only a local expiry hint, not authentication.
        try:
            parts=direct.split('.')
            if len(parts)!=3 or len(parts[1])>16000:return data
            payload=json.loads(base64.urlsafe_b64decode(parts[1]+'='*(-len(parts[1])%4)))
            exp=n.number(payload.get('exp'))
            if exp is not None:
                data['jwt_expires_at']=datetime.fromtimestamp(exp,UTC).isoformat()
                data['state']='expired' if exp<=time.time() else 'expiring' if exp-time.time()<86400 else 'expiry_hint_ok'
            custom=payload.get('expired_at')
            if isinstance(custom,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})?',custom):data['issuer_expired_at']=custom
        except (ValueError,TypeError,OverflowError,OSError,AttributeError):pass
        return data

    def read_config(self):
        path = Path(self.s.magma_config_path)
        if not path.is_absolute():
            path = Path(self.s.data_dir).parent / path
        if not path.exists():
            return {}, 'Konfigurasi endpoint MAGMA belum diisi.'
        try:
            if path.stat().st_size > 100_000:
                raise ValueError()
            obj = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(obj, dict):
                raise ValueError()
            return obj, None
        except (OSError, ValueError):
            return {}, 'Konfigurasi MAGMA tidak valid.'

    # Read timeout for upstream calls; one-off batch jobs may raise it.
    upstream_timeout = 8.0

    async def request(self, method, url, *, params=None, json_body=None, form=None, headers=None, max_bytes=4_000_000):
        try:
            async with self.io:
                async with asyncio.timeout(self.upstream_timeout + 4):
                    async with httpx.AsyncClient(timeout=httpx.Timeout(self.upstream_timeout, connect=4.0), follow_redirects=False,
                                                  transport=self.transport, trust_env=False) as client:
                        async with client.stream(method, url, params=params, json=json_body, data=form, headers=headers) as r:
                            if r.status_code in (401,403):
                                if r.status_code == 403 and 'text/html' in r.headers.get('content-type', ''):
                                    raise FeedError('unavailable', 'Gateway MAGMA menolak request (HTTP 403 HTML).', 403)
                                raise FeedError('auth_required', 'Akses upstream ditolak (401/403). Periksa kredensial dan izin.', r.status_code)
                            if r.status_code == 429:
                                delay = r.headers.get('retry-after', '')
                                raise FeedError('unavailable', 'Batas permintaan upstream tercapai.', 429,
                                                int(delay) if delay.isdecimal() and len(delay) <= 8 else None)
                            if not 200 <= r.status_code < 300:
                                raise FeedError('unavailable', f'Upstream HTTP {r.status_code}.')
                            chunks = bytearray()
                            async for c in r.aiter_bytes():
                                chunks.extend(c)
                                if len(chunks) > max_bytes:
                                    raise FeedError('invalid_response', 'Respons upstream melebihi batas ukuran.')
                            return bytes(chunks), r.headers.get('content-type', '').split(';')[0].lower()
        except (httpx.HTTPError, TimeoutError):
            raise FeedError('unavailable', 'Upstream tidak dapat dihubungi atau timeout.') from None

    async def json(self, url, **kwargs):
        raw, _ = await self.request('GET', url, **kwargs)
        return json.loads(raw)

    async def cached(self, key, fetch, ttl=60, max_stale=21600):
        # In-memory fast path; persistent normalized last-known-good, never store errors.
        # Monotonic time in RAM; UTC epoch for persistence across process restarts.
        def present(entry, hit):
            result=entry['result']
            if result['state']=='stale': self.metrics['stale_served']+=1
            return {**result,'cache':{'hit':hit,'ttl_seconds':ttl,'max_stale_seconds':max_stale,
                         'age_seconds':max(0,round(time.monotonic()-entry['saved'])) if result['data'] is not None else None,
                         'retry_after_seconds':max(0,round(entry['until']-time.monotonic()))}}
        now=time.monotonic(); entry=self.entries.get(key)
        if entry and entry['until']>now:
            self.entries.move_to_end(key); self.metrics['memory_hits']+=1
            return present(entry,'memory')
        if key not in self.locks and len(self.locks)>=64:
            return dict(state='unavailable',message='Server sibuk.',fetched_at=None,data=None)
        lock=self.locks.setdefault(key,asyncio.Lock())
        async with lock:
            try:
                now=time.monotonic();entry=self.entries.get(key)
                if entry and entry['until']>now:
                    self.metrics['memory_hits']+=1;return present(entry,'memory')
                diskkey=self.disk_key(key)
                if entry is None and self.disk:
                    record=await asyncio.to_thread(self.disk.get,diskkey)
                    if record is not None:
                        age=time.time()-record['saved']
                        if 0<=age<=max_stale:
                            self.metrics['disk_hits']+=1
                            entry=dict(until=now+ttl-age,saved=now-age,failures=0,result=dict(state='ok',message=None,
                                       fetched_at=datetime.fromtimestamp(record['saved'],UTC).isoformat(),data=record['data']))
                            if age<ttl:
                                self.entries[key]=entry;self.entries.move_to_end(key)
                                while len(self.entries)>256:self.entries.popitem(last=False)
                                return present(entry,'disk')
                try:
                    data=await fetch(); now=time.monotonic()
                    result=dict(state='ok',message=None,fetched_at=datetime.now(UTC).isoformat(),data=data)
                    saved=now;until=now+ttl;failures=0; self.metrics['upstream_success']+=1
                    if self.disk and not await asyncio.to_thread(self.disk.put,diskkey,data): self.metrics['disk_write_failure']+=1
                except FeedError as e:
                    result=dict(state=e.state,message=e.message,fetched_at=None,data=None)
                except (ValueError,TypeError,KeyError,AttributeError,OverflowError,n.ET.ParseError):
                    result=dict(state='invalid_response',message='Format respons upstream tidak sesuai kontrak.',fetched_at=None,data=None)
                if result['state']!='ok':
                    now=time.monotonic();self.metrics['upstream_failure']+=1
                    failures=min(6,1+(entry or {}).get('failures',0));saved=0.0
                    until=now+min(900,45*2**(failures-1)); failure=result['state']
                    # Authentication failure may serve previously approved PUBLIC snapshots,
                    # never raw authenticated data; not_configured always disables delivery.
                    if entry and entry['result']['data'] is not None and 0<=now-entry['saved']<=max_stale and failure!='not_configured':
                        saved=entry['saved']; result.update(state='stale',upstream_state=failure,fetched_at=entry['result']['fetched_at'],data=entry['result']['data'])
                        until=min(until,saved+max_stale)
                new=dict(until=until,saved=saved,result=result,failures=failures)
                self.entries[key]=new;self.entries.move_to_end(key)
                while len(self.entries)>256:self.entries.popitem(last=False)
                return present(new,'upstream' if result['state']=='ok' else 'fallback' if result['state']=='stale' else 'error')
            finally:
                if not getattr(lock,'_waiters',None):self.locks.pop(key,None)

    async def bmkg(self, dataset):
        urls = {
            'latest': self.s.bmkg_autogempa_url,
            'significant': self.s.bmkg_terkini_url,
            'felt': self.s.bmkg_dirasakan_url,
        }
        async def fetch():
            return n.bmkg(await self.json(urls[dataset]), dataset)
        return await self.cached('bmkg:'+dataset, fetch, 60)

    async def usgs(self):
        async def fetch():
            now = datetime.now(UTC)
            p = dict(format='geojson', starttime=(now-timedelta(days=7)).isoformat(timespec='seconds'),
                     minlatitude=-11.5,maxlatitude=6.5,minlongitude=94.5,maxlongitude=141.5,
                     minmagnitude=2.5, eventtype='earthquake', orderby='time', limit=1000)
            return n.usgs(await self.json(USGS_QUERY, params=p))
        return await self.cached('usgs', fetch, 120)

    async def stations(self):
        async def fetch():
            now=datetime.now(UTC)
            params=dict(format='text',level='station',includerestricted='false',nodata=204,
                        starttime=now.strftime('%Y-%m-%dT%H:%M:%S'),**obs.BBOX)
            raw,_=await self.request('GET',obs.STATION_QUERY,params=params)
            return obs.station_text(raw)
        return await self.cached('stations',fetch,21600,7*86400)

    async def usgs_detail(self, event_id):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',event_id):
            raise FeedError('not_configured','ID kejadian USGS tidak valid.')
        async def fetch():
            obj=await self.json(USGS_QUERY,params={'format':'geojson','eventid':event_id})
            return obs.usgs_detail(obj)
        return await self.cached('usgs-detail:'+event_id,fetch,600,86400)

    async def comparison(self):
        # Cross-check the two catalogues this deployment actually ingests: USGS and BMKG.
        u, b = await asyncio.gather(self.usgs(), self.bmkg('latest'))
        meta={k:{field:f.get(field) for field in ('state','fetched_at','message','cache')} for k,f in [('usgs',u),('bmkg',b)]}
        data=obs.compare(u['data'],b['data']) if u['data'] is not None and b['data'] is not None else None
        return dict(feeds=meta,data=data)

    async def cap(self):
        async def fetch():
            raw, _ = await self.request('GET', n.CAP_ROOT+'feed')
            return n.cap_feed(raw)
        return await self.cached('cap', fetch, 30)

    async def cap_notice(self, key):
        if n.cap_key(n.CAP_ROOT+key) != key:
            raise FeedError('not_configured', 'ID CAP tidak valid.')
        async def fetch():
            raw, _ = await self.request('GET', n.CAP_ROOT+key)
            detail = n.cap_detail(raw)
            if detail['scope'] != 'Public':
                raise FeedError('invalid_response', 'CAP bukan untuk publik.')
            return detail
        result = await self.cached('cap:'+key, fetch, 30 if '/latest/' in key else 21600, 21600)
        if result['data']:
            # A cached notice can expire during its cache lifetime.
            d = dict(result['data']); expiry = d.get('expires')
            d['validity'] = 'expired' if expiry and datetime.fromisoformat(expiry) <= datetime.now(UTC) else 'not_expired' if expiry else 'unknown'
            return {**result, 'data': d}
        return result

    def read_auth_cache(self, identity):
        try:
            info = self.auth_cache.stat()
            # POSIX permission bits do not exist on Windows (st_mode is always 0o666),
            # so only enforce the "no group/other access" rule where it is meaningful.
            too_open = os.name != 'nt' and info.st_mode & 0o077
            if not self.auth_cache.is_file() or too_open or info.st_size > 20_000:
                return {}
            cached = json.loads(self.auth_cache.read_text(encoding='utf-8'))
            return cached if isinstance(cached, dict) and cached.get('identity') == identity else {}
        except (OSError, ValueError):
            return {}

    def store_auth_cache(self, payload):
        # Write a private replacement before moving it into the cache.
        temp = None
        try:
            self.auth_cache.parent.mkdir(parents=True, exist_ok=True)
            # mkstemp creates the file 0o600 on POSIX; the explicit chmod keeps it
            # private after the atomic replace. os.replace is atomic on Windows too,
            # while Path.replace can fail when the target is momentarily open.
            handle, name = tempfile.mkstemp(dir=self.auth_cache.parent, prefix='.magma-auth-', suffix='.tmp')
            temp = Path(name)
            with os.fdopen(handle, 'w', encoding='utf-8') as file:
                json.dump(payload, file)
            if os.name != 'nt':
                os.chmod(temp, 0o600)
            os.replace(temp, self.auth_cache)
            temp = None
        except OSError:
            raise FeedError('unavailable', 'Cache token MAGMA tidak dapat disimpan.') from None
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    def claim_login(self, identity, rejected, now):
        # Serialize the short reservation across workers sharing this data directory.
        try:
            self.auth_cache.parent.mkdir(parents=True, exist_ok=True)
            lock_file = self.auth_cache.with_suffix('.lock')
            with closing(sqlite3.connect(lock_file)) as lock:
                lock.execute('BEGIN IMMEDIATE')
                cache = self.read_auth_cache(identity)
                cached_token = cache.get('token')
                if isinstance(cached_token, str) and cached_token and cached_token != rejected and (n.number(cache.get('expires')) or 0) > now:
                    return cache, False
                if cached_token == rejected and rejected:
                    cache.pop('token', None)
                    self.store_auth_cache(cache)
                if (n.number(cache.get('retry_at')) or 0) > now:
                    return cache, False
                reserved = {'identity': identity, 'retry_at': now + LOGIN_WINDOW}
                self.store_auth_cache(reserved)
                return reserved, True
        except (OSError, sqlite3.Error):
            raise FeedError('unavailable', 'Cache token MAGMA tidak dapat dikunci.') from None

    async def bearer(self, rejected=None):
        direct = self.s.magma_bearer_token.get_secret_value().strip()
        if direct:
            if self.token_status()['state']=='expired':
                raise FeedError('auth_required','Klaim exp token MAGMA telah kedaluwarsa; isi token baru pada server.')
            return direct
        async with self.token_lock:
            if self.token and self.token != rejected and time.monotonic() < self.token_until:
                return self.token
            login = self.config.get('login') or {}
            if not isinstance(login, dict) or not login.get('path') or not login.get('token_path'):
                raise FeedError('not_configured', 'URL login dan mapping token MAGMA belum dikonfigurasi.')
            secret = self.s.magma_secret_key.get_secret_value()
            app_id = self.s.magma_app_id
            if not app_id or not secret:
                raise FeedError('auth_required', 'Isi MAGMA_APP_ID dan MAGMA_SECRET_KEY pada .env server.')
            mode = login.get('encoding', 'json')
            if mode == 'query' and login['path'] != LOGIN_PATH:
                raise FeedError('not_configured', 'Login query hanya diizinkan pada endpoint stakeholder MAGMA.')
            if mode not in ('json', 'form', 'query'):
                raise FeedError('not_configured', 'Encoding login belum didukung.')
            params = {'app_id': '$APP_ID', 'secret_key': '$SECRET_KEY'} if mode == 'query' else login.get('body')
            if not isinstance(params, dict) or '$APP_ID' not in params.values() or '$SECRET_KEY' not in params.values():
                raise FeedError('not_configured', 'Mapping login harus memuat $APP_ID dan $SECRET_KEY.')
            values = {k: app_id if v == '$APP_ID' else secret if v == '$SECRET_KEY' else v for k, v in params.items()}
            now = time.time()
            if mode == 'query':
                identity = hashlib.sha256(json.dumps([app_id, secret, login], sort_keys=True).encode()).hexdigest()
                attempt, reserved = await asyncio.to_thread(self.claim_login, identity, rejected, now)
                cached_token = attempt.get('token')
                valid_for = (n.number(attempt.get('expires')) or 0) - now
                if isinstance(cached_token, str) and cached_token and cached_token != rejected and valid_for > 0:
                    self.token, self.token_until = cached_token, time.monotonic() + valid_for
                    self.login_state = 'login_ok'
                    return cached_token
                if rejected and self.token == rejected:
                    self.token, self.token_until = None, 0
                if not reserved:
                    self.login_state = 'login_deferred'
                    raise FeedError('unavailable', attempt.get('message') or
                                    'Login MAGMA dijeda sesuai batas permintaan upstream.',
                                    retry_after=max(0, math.ceil((n.number(attempt.get('retry_at')) or now) - now)))
            try:
                raw, _ = await self.request('POST', official_path(login['path']),
                    params=values if mode=='query' else None, json_body=values if mode=='json' else None,
                    form=values if mode=='form' else None, headers={'Accept': 'application/json'}, max_bytes=100_000)
                obj = json.loads(raw)
                token = n.at(obj, login['token_path'])
                if not isinstance(token, str) or not token or len(token)>10000 or re.search(r'\s',token):
                    raise FeedError('invalid_response', 'Token login tidak ditemukan pada response.')
            except FeedError as e:
                self.login_state = e.state
                if mode == 'query':
                    attempt['message'] = e.message
                    if e.retry_after is not None:
                        attempt['retry_at'] = max(attempt['retry_at'], now + e.retry_after)
                    await asyncio.to_thread(self.store_auth_cache, attempt)
                    e.retry_after = math.ceil(attempt['retry_at'] - now)
                raise
            ttl = max(1, min((n.number(n.at(obj, login.get('expires_in_path'))) or 300) - 10, 1800))
            if mode == 'query':
                expiry = obj.get('expired_at')
                if not isinstance(expiry, str) or not re.match(r'^\d{4}-\d{2}-\d{2}(?:$|[ T])', expiry):
                    raise FeedError('invalid_response', 'Tanggal kedaluwarsa token MAGMA tidak sesuai kontrak.')
                # MAGMA expires the token at midnight UTC following the published date.
                valid_until = datetime.fromisoformat(expiry[:10]).replace(tzinfo=UTC) + timedelta(days=1)
                ttl = valid_until.timestamp() - now - 10
                if ttl <= 0:
                    raise FeedError('auth_required', 'Token yang diterbitkan MAGMA sudah kedaluwarsa.')
                await asyncio.to_thread(self.store_auth_cache, {
                    **attempt, 'token': token, 'expires': now + ttl,
                })
            self.token, self.token_until = token, time.monotonic() + ttl
            self.login_state = 'login_ok'
            return token

    async def magma_json(self, path, params):
        url = official_path(path)
        token = await self.bearer()
        try:
            return await self.json(url, params=params, headers={'Authorization': 'Bearer ' + token})
        except FeedError as e:
            if e.status != 401 or self.s.magma_bearer_token.get_secret_value().strip():
                raise
            replacement = await self.bearer(rejected=token)
            return await self.json(url, params=params, headers={'Authorization': 'Bearer ' + replacement})

    def spec(self, name):
        endpoints = self.config.get('endpoints')
        spec = endpoints.get(name) if isinstance(endpoints,dict) else None
        if not isinstance(spec,dict) or not spec.get('path'):
            raise FeedError('not_configured', self.config_error or 'Endpoint belum dipetakan dari koleksi Postman MAGMA.')
        if spec.get('public_display') is not True:
            raise FeedError('not_configured', 'Publikasi endpoint belum disetujui di konfigurasi server.')
        return spec

    def magma_interval(self, name, spec):
        value = spec.get('sync_interval_seconds')
        return value if type(value) is int and 300 <= value <= 86400 else MAGMA_INTERVALS[name]

    async def magma(self, name):
        try:
            spec = self.spec(name)
        except FeedError as e:
            return dict(state=e.state, message=e.message, fetched_at=None, data=None)
        key = self.disk_key('magma:'+name)
        try:
            record = await asyncio.to_thread(self.magma_store.state, key)
            saved = record.get('saved')
            data = record.get('data')
            if saved is not None and name in ('earthquake','landslide') and spec['path'] == MAGMA_CATALOGS[name]:
                data, _ = await asyncio.to_thread(self.magma_store.search, key, None, None, '', 60, 0)
            if saved is None and self.disk:
                previous = await asyncio.to_thread(self.disk.get, key)
                if previous:
                    saved, data = previous['saved'], previous['data']
            gate = await asyncio.to_thread(self.magma_store.state, self.disk_key('magma:upstream'))
        except (sqlite3.Error, OSError, ValueError):
            return dict(state='unavailable', message='Penyimpanan lokal MAGMA tidak dapat dibaca.', fetched_at=None, data=None)
        ttl = self.magma_interval(name, spec)
        max_stale = max(ttl+120, 86400*3 if name in ('earthquake','landslide') else 21600)
        now = time.time()
        age = max(0, round(now - saved)) if saved is not None else None
        error = record.get('error') or (gate.get('error') if gate.get('next_run', 0) > now else None)
        if age is None:
            return dict(state=error['state'] if error else 'loading',
                        message=error['message'] if error else 'Menunggu sinkronisasi MAGMA pertama.',
                        fetched_at=None, data=None)
        if age > max_stale:
            state, data = 'unavailable', None
        elif age > ttl+120 or error:
            state = 'stale'
        else:
            state = 'ok'
        return dict(state=state, data=data, fetched_at=datetime.fromtimestamp(saved, UTC).isoformat(),
                    message=error['message'] if error else None,
                    upstream_state=error['state'] if error else None,
                    cache=dict(hit='disk', ttl_seconds=ttl, max_stale_seconds=max_stale, age_seconds=age))

    async def magma_archive(self, name, start, end, query, limit, offset):
        if self.spec(name)['path'] != MAGMA_CATALOGS[name]:
            raise FeedError('not_configured', 'Arsip MAGMA untuk sumber ini belum dikonfigurasi.')
        key = self.disk_key('magma:'+name)
        try:
            rows, total = await asyncio.to_thread(self.magma_store.search, key, start, end, query, limit, offset)
            progress = await asyncio.to_thread(self.magma_store.state, key+':history')
            current = await asyncio.to_thread(self.magma_store.state, key)
        except (sqlite3.Error, OSError, ValueError):
            raise FeedError('unavailable', 'Arsip lokal MAGMA tidak dapat dibaca.') from None
        return dict(data=rows, total=total, backfill_complete=bool(progress.get('complete')),
                    available=bool(current.get('saved') or progress.get('end') or progress.get('volcanoes')))

    async def pvmbg_web(self):
        """One public archive request, shared by both domains; 30-minute TTL."""
        async def fetch():
            raw, ct = await self.request('GET', pw.ARCHIVE, max_bytes=2_000_000,
                headers={'Accept':'text/html', 'User-Agent':'Rutantara/4.1 (public report index)'})
            if ct != 'text/html':
                raise FeedError('invalid_response', 'Arsip Badan Geologi bukan halaman HTML.')
            return pw.parse_archive(raw)
        result = await self.cached('pvmbg-web:index', fetch, 1800, 7*86400)
        feeds = {}
        for kind in ('earthquake', 'landslide'):
            rows = [r for r in (result['data'] or []) if r['kind']==kind]
            if rows:
                feeds['pvmbg_web_'+kind] = {**result, 'data':rows, 'source_url':pw.ARCHIVE,
                    'message':(result['message']+' · ' if result['message'] else '')+'Indeks halaman pertama; bukan API MAGMA atau peringatan aktif.'}
            else:
                # Explicit historical reference, not a successful request or a live cache.
                feeds['pvmbg_web_'+kind] = dict(state='archive', fetched_at=None, data=pw.references(kind),
                    upstream_state=result['state'], source_url=pw.ARCHIVE, verified_on='2026-12-12',
                    message='Referensi arsip bawaan (diperiksa 12 Des 2026). '+
                    ('Tidak ada entri jenis ini pada halaman pertama.' if result['state']=='ok' else (result.get('message') or 'Arsip belum berhasil diambil.')))
        return feeds

    async def dashboard(self):
        tasks = {'bmkg_latest':self.bmkg('latest'),'bmkg_significant':self.bmkg('significant'),'bmkg_felt':self.bmkg('felt'),
                 'usgs':self.usgs(),'stations':self.stations(),'magma_cap':self.cap(), **{key:self.magma(name) for name,key in DOMAINS.items()}}
        values, web_feeds = await asyncio.gather(asyncio.gather(*tasks.values()), self.pvmbg_web())
        return dict(generated_at=datetime.now(UTC).isoformat(), feeds={**dict(zip(tasks,values)), **web_feeds},
                    wms_layers=self.layers(), lookup_available=self.lookup_spec() is not None, cache=await self.cache_status(), magma_auth=self.token_status(),
                    coverage={'usgs':'7 hari, M≥2.5, bounding box Indonesia, maks. 1000 kejadian',
                              'stations':'Metadata EarthScope, bukan status alat langsung',
                              'bmkg':'Terbaru + 15 M≥5 + 15 dirasakan; bukan katalog lengkap',
                              'pvmbg_web':'Indeks laporan publik Badan Geologi, halaman pertama; tidak untuk navigasi atau peringatan.',
                              'magma':'CAP adalah notifikasi vulkanik, bukan feed peringatan tsunami.'})

    def lookup_spec(self):
        p = self.config.get('lookup')
        return p if isinstance(p,dict) and p.get('path') and (p.get('fields') or p.get('format') == 'location_awareness') and p.get('public_display') is True else None

    async def lookup(self, lat, lon):
        spec = self.lookup_spec()
        if not spec:
            raise FeedError('not_configured','Endpoint point-in-polygon belum dikonfigurasi.')
        names = spec.get('params') or {}
        if not isinstance(names,dict) or not names.get('lat') or not names.get('lon') or names['lat']==names['lon']:
            raise FeedError('not_configured','Mapping parameter lokasi belum lengkap.')
        obj = await self.json(official_path(spec['path']), params={names['lat']:lat,names['lon']:lon})
        # No caching of exact user coordinates or raw result.
        if spec.get('format') == 'location_awareness':
            return n.magma_location(obj)
        return n.mapped(obj, spec, 'lookup')

    def layers(self):
        wms = self.config.get('wms')
        if not isinstance(wms,dict) or not wms.get('path'):
            return []
        layers = wms.get('layers')
        if not isinstance(layers,list):
            return []
        return [{'id':a['id'],'label':n.text(a.get('label'),120) or a['id']} for a in layers[:20]
                if isinstance(a,dict) and isinstance(a.get('id'),str) and re.fullmatch(r'[a-z0-9_-]{1,40}',a['id']) and isinstance(a.get('name'),str) and re.fullmatch(r'[A-Za-z0-9_:.-]{1,150}',a['name'])]

    async def tile(self, layer, z, x, y):
        if layer not in {a['id'] for a in self.layers()} or not 0<=z<=18 or not 0<=x<2**z or not 0<=y<2**z:
            raise FeedError('not_configured','Layer atau tile tidak valid.')
        wms = self.config['wms']; spec = next(a for a in wms['layers'] if a.get('id')==layer)
        edge = math.pi*6378137; step = 2*edge/(2**z)
        bbox = (x*step-edge,edge-(y+1)*step,(x+1)*step-edge,edge-y*step)
        params = dict(service='WMS',request='GetMap',version='1.1.1',layers=spec['name'],styles='',srs='EPSG:3857',
                      bbox=','.join(map(str,bbox)),width=256,height=256,format='image/png',transparent='true',tiled='true')
        raw, ct = await self.request('GET', official_path(wms['path']), params=params,max_bytes=1_000_000)
        if ct!='image/png' or not raw.startswith(b'\x89PNG\r\n\x1a\n'):
            raise FeedError('invalid_response','WMS bukan PNG valid.')
        return raw

    async def seismic_image(self, media_id):
        if not re.fullmatch(r'[a-f0-9]{32}', media_id):
            raise FeedError('not_configured','Media seismogram tidak valid.')
        result = await self.magma('seismic')
        url = next((a.get('image_url') for a in (result['data'] or []) if a.get('media_id') == media_id), None)
        if not n.magma_link(url, image=True):
            raise FeedError('not_configured','Media tidak ditemukan pada feed publik terpetakan.')
        # No credential forwarded to media hosts; only allow image PNG or JPEG.
        raw, ct = await self.request('GET',url,max_bytes=3_000_000)
        if ct == 'image/png' and raw.startswith(b'\x89PNG\r\n\x1a\n'):
            return raw, ct
        if ct in ('image/jpeg','image/jpg') and raw.startswith(b'\xff\xd8\xff'):
            return raw, 'image/jpeg'
        raise FeedError('invalid_response','Media bukan PNG/JPEG publik yang valid.')

    async def shakemap(self, name):
        if len(name)>100 or not re.fullmatch(r'[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.jpg',name,re.I):
            raise FeedError('not_configured','Nama ShakeMap tidak valid.')
        state = 'unavailable'
        for base_url in ('https://cdn.bmkg.go.id/', 'https://bmkg-content-inatews.storage.googleapis.com/'):
            try:
                raw, ct = await self.request('GET', base_url + name, max_bytes=3_000_000)
            except FeedError as error:
                state = error.state
                continue
            if ct in ('image/jpeg', 'image/jpg') and raw.startswith(b'\xff\xd8\xff'):
                return raw
            state = 'invalid_response'
        raise FeedError(state, 'Gambar ShakeMap BMKG tidak tersedia dari sumber resmi.')
