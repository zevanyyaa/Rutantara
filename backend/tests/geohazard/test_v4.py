"""Synthetic regression cases; no API credentials or live data required."""
import asyncio
from contextlib import closing
import base64
import copy
import json
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import httpx
from pydantic import SecretStr
from app.domain.geohazard.service import GeoService, FeedError
from app.domain.geohazard.magma_sync import sync_magma
from app.domain.geohazard.cache import DiskCache
from app.domain.geohazard import observatory as o, normalize as n
from fixtures import BMKG_URLS, USGS, BMKG, CAP, MAPPING, magma_response

EMSC=b'#EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName\nxyz|2026-12-11T00:00:00|-6.4|106.8|20|EMSC|RTS|||mb|4.2|EMSC|UJI EMSC'
STATIONS=b'#Network|Station|Latitude|Longitude|Elevation|SiteName|StartTime|EndTime\nZZ|TEST|-6.4|106.8|10|Fixture|2000-01-01T00:00:00|'

class ObservatoryTests(unittest.TestCase):
    def test_emsc_text(self):
        a=o.emsc_text(EMSC)[0];self.assertEqual((a['lat'],a['lon'],a['magnitude']),(-6.4,106.8,4.2));self.assertEqual(a['time'],'2026-12-11T00:00:00+00:00')
    def test_emsc_empty(self):self.assertEqual(o.emsc_text(b''),[])
    def test_emsc_bad_response(self):
        with self.assertRaises(ValueError):o.emsc_text(b'<html>error</html>')
    def test_station_text(self):
        a=o.station_text(STATIONS)[0];self.assertEqual(a['id'],'ZZ.TEST');self.assertIsNone(a['end'])
    def test_station_region(self):
        with self.assertRaises(ValueError):o.station_text(STATIONS.replace(b'-6.4',b'82'))
    def test_mutual_unique(self):
        a=n.usgs(USGS)[0];b={**a,'id':'emsc:1','magnitude':a['magnitude']+0.1,'lon':a['lon']+0.1};r=o.compare([a],[b]);self.assertEqual(r['matched'],1);self.assertGreater(r['pairs'][0]['delta_km'],0)
    def test_ambiguous(self):
        a=n.usgs(USGS)[0];b={**a,'id':'emsc:1'};r=o.compare([a],[b,{**b,'id':'emsc:2'}]);self.assertEqual(r['matched'],0);self.assertEqual(r['ambiguous_left'],1)
    def test_not_match_far(self):
        a=n.usgs(USGS)[0];self.assertEqual(o.compare([a],[{**a,'id':'x','lon':120}])['matched'],0)
    def test_not_match_time(self):
        a=n.usgs(USGS)[0];b={**a,'id':'x','time':(datetime.fromisoformat(a['time'])+timedelta(minutes=2)).isoformat()};self.assertEqual(o.compare([a],[b])['matched'],0)
    def test_usgs_products(self):
        a=copy.deepcopy(USGS['features'][0]);a['properties']['products']={'shakemap':[{'source':'us','status':'UPDATE'}],'pager':[{'status':'DELETE'}]};self.assertEqual([p['type'] for p in o.usgs_detail(a)['products']],['shakemap'])

class CacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name);self.cfg=self.path/'magma.json';self.settings=SimpleNamespace(**BMKG_URLS,data_dir=self.path,magma_config_path=str(self.cfg),magma_app_id='test',magma_bearer_token=SecretStr('fixture-token'),magma_secret_key=SecretStr('fixture-secret'));self.calls=0
    def good(self,r):self.calls+=1;return httpx.Response(200,json=BMKG)
    def bad(self,r):self.calls+=1;return httpx.Response(503)
    def service(self,transport):return GeoService(self.settings,httpx.MockTransport(transport))
    def age(self,s,seconds):
        with closing(sqlite3.connect(s.disk.path)) as db, db:db.execute('UPDATE snapshots SET saved=saved-?',(seconds,))
    async def test_fresh_restart(self):
        a=self.service(self.good);r=await a.bmkg('latest');b=self.service(self.bad);rr=await b.bmkg('latest');self.assertEqual(rr['cache']['hit'],'disk');self.assertEqual(rr['data'],r['data']);self.assertEqual(self.calls,1)
    async def test_stale_restart(self):
        a=self.service(self.good);await a.bmkg('latest');self.age(a,90);b=self.service(self.bad);r=await b.bmkg('latest');self.assertEqual(r['state'],'stale');self.assertEqual(r['upstream_state'],'unavailable');self.assertEqual(self.calls,2);await b.bmkg('latest');self.assertEqual(self.calls,2)
    async def test_expired_restart(self):
        a=self.service(self.good);await a.bmkg('latest');self.age(a,22000);b=self.service(self.bad);r=await b.bmkg('latest');self.assertIsNone(r['data']);self.assertEqual(r['state'],'unavailable')
    async def test_auth_fallback_public_only(self):
        spec = {**MAPPING, 'path': '/data/api/mock-earthquake'}
        self.cfg.write_text(json.dumps({'endpoints': {'earthquake': spec}}))
        a = self.service(lambda r: httpx.Response(200, json=magma_response('earthquake')))
        await sync_magma(a)
        r = await a.magma('earthquake')
        key = a.disk_key('magma:earthquake')
        a.magma_store.save(key, {**a.magma_store.state(key), 'next_run': 0})
        b = self.service(lambda r: httpx.Response(401))
        await sync_magma(b)
        rr = await b.magma('earthquake')
        assert rr['state'] == 'stale'
        assert rr['upstream_state'] == 'auth_required'
        assert r['data'] == rr['data']
        assert b'fixture-token' not in a.magma_store.path.read_bytes()
        assert b'private_field' not in a.magma_store.path.read_bytes()
        self.cfg.write_text(json.dumps({'endpoints': {'earthquake': {**spec, 'public_display': False}}}))
        assert (await self.service(self.bad).magma('earthquake'))['data'] is None
    async def test_auth_rotation_same_scope(self):
        self.cfg.write_text(json.dumps({'endpoints': {'earthquake': {**MAPPING, 'path': '/data/api/mock-earthquake'}}}))
        a = self.service(self.bad)
        key = a.disk_key('magma:earthquake')
        assert a.disk.put(key, n.mapped(magma_response('earthquake'), MAPPING, 'earthquake'))
        self.settings.magma_bearer_token = SecretStr('new-token')
        r = await self.service(self.bad).magma('earthquake')
        assert r['cache']['hit'] == 'disk'
        assert self.calls == 0
    async def test_auth_expiry_hint(self):
        token='x.'+base64.urlsafe_b64encode(json.dumps({'exp':time.time()-10}).encode()).decode().rstrip('=')+'.x';self.settings.magma_bearer_token=SecretStr(token);a=self.service(self.bad);self.assertEqual(a.token_status()['state'],'expired');self.assertNotIn(token,json.dumps(a.token_status()));
        with self.assertRaises(FeedError):await a.bearer()
    async def test_singleflight(self):
        a=self.service(self.good);await asyncio.gather(*[a.bmkg('latest') for _ in range(25)]);self.assertEqual(self.calls,1)
    async def test_empty_emsc(self):
        a=self.service(lambda r:httpx.Response(204));self.assertEqual((await a.emsc())['data'],[])
    async def test_station_metadata_query(self):
        def handler(r):
            self.assertEqual(r.url.host,'service.earthscope.org');self.assertEqual(r.url.params['level'],'station');self.assertEqual(r.url.params['includerestricted'],'false');self.assertNotIn('authorization',r.headers);return httpx.Response(200,content=STATIONS)
        a=self.service(handler);r=await a.stations();self.assertEqual(r['data'][0]['id'],'ZZ.TEST')
    async def test_cache_disabled(self):
        self.settings.geohazard_cache_enabled=False;a=self.service(self.good);await a.bmkg('latest');self.assertEqual((await a.cache_status())['persistent']['state'],'disabled');self.assertFalse((self.path/'cache').exists())
    async def test_corrupt_disk(self):
        a=self.service(self.good);a.disk.path.parent.mkdir();a.disk.path.write_bytes(b'bad sqlite');r=await a.bmkg('latest');self.assertEqual(r['state'],'ok');self.assertEqual(a.metrics['disk_write_failure'],1)
    async def test_usgs_detail_path(self):
        a=self.service(self.bad)
        with self.assertRaises(FeedError):await a.usgs_detail('../unsafe')
        self.assertEqual(self.calls,0)
    async def test_quota(self):
        c=DiskCache(self.path/'limit.sqlite',max_bytes=1024*1024,max_rows=2)
        for i in range(4):self.assertTrue(c.put(str(i),{'value':'x'*10}));
        self.assertEqual(c.stats()['entries'],2);self.assertIsNone(c.get('0'))

if __name__=='__main__':unittest.main()
