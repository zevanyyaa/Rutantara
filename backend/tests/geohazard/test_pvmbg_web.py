"""Synthetic HTML fixtures matching the official archive link structure.
Live HTTP access is not assumed by these tests.
"""
import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import closing
import sqlite3

import httpx
from pydantic import SecretStr
from app.domain.geohazard import pvmbg_web as pw
from app.domain.geohazard.service import GeoService

EQ = '/media-center/vsi/analisis-geologi/499c72d6-27f3-4c2c-82f7-5ecbde2f2644'
GT = '/media-center/vsi/kejadian-gerakan-tanah/65e862d6-9f63-4bca-9e76-f2088a01c3dc'
HTML = f'''<html><body><h3><a href="{EQ}">Analisis geologi kejadian <b>gempa bumi</b> di Melonguane tanggal 22 November 2026</a></h3><a href="{EQ}">Selengkapnya</a>
<h3><a href="{pw.ROOT+GT}">Laporan pemeriksaan lahan relokasi di Batahan</a></h3></body></html>'''.encode()

class ParserTests(unittest.TestCase):
    def test_archive_links_and_titles(self):
        rows=pw.parse_archive(HTML);self.assertEqual(len(rows),2);self.assertEqual(rows[0]['report_date'],'2026-11-22');self.assertEqual(rows[0]['url'],pw.ROOT+EQ);self.assertEqual(rows[1]['kind'],'landslide')
    def test_no_unverified_geometry_or_time(self):
        for r in pw.parse_archive(HTML):
            self.assertIsNone(r['time']);self.assertIsNone(r['lat']);self.assertIsNone(r['lon']);self.assertIsNone(r['magnitude']);self.assertFalse(r['historical_reference'])
    def test_url_allowlist(self):
        for url in ['https://example.com'+EQ,'https://geologi.esdm.go.id@evil.test'+EQ,EQ+'?a=b','//evil.test'+EQ,EQ+'/extra','javascript:alert(1)']:
            self.assertIsNone(pw.report_url(url))
    def test_wrong_html(self):
        with self.assertRaises(ValueError):pw.parse_archive(b'<html>Login or unavailable</html>')
    def test_title_date_invalid(self):
        self.assertIsNone(pw.title_date('31 Februari 2026'))
    def test_refs_are_historical(self):
        for kind in ('earthquake','landslide'):
            self.assertTrue(pw.references(kind))
            for row in pw.references(kind):
                self.assertTrue(row['historical_reference']);self.assertIsNotNone(pw.report_url(row['url']));self.assertIsNone(row['time'])

class CacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name);self.calls=0
        self.settings=SimpleNamespace(data_dir=self.base,magma_config_path=str(self.base/'magma.json'),magma_app_id='fixture-app',magma_bearer_token=SecretStr('fixture-secret-token'),magma_secret_key=SecretStr('fixture-key'))
    def make(self, fn):return GeoService(self.settings,transport=httpx.MockTransport(fn))
    def good(self,req):
        self.calls+=1;self.assertEqual(str(req.url),pw.ARCHIVE);self.assertNotIn('authorization',req.headers);self.assertNotIn('fixture-secret-token',str(req.url));return httpx.Response(200,content=HTML,headers={'content-type':'text/html; charset=UTF-8'})
    def fail(self,req):
        self.calls+=1;return httpx.Response(503)
    async def test_live_separate_and_disk_restart(self):
        a=self.make(self.good);r=await a.pvmbg_web();self.assertEqual(r['pvmbg_web_earthquake']['state'],'ok');self.assertEqual(r['pvmbg_web_landslide']['data'][0]['kind'],'landslide');self.assertEqual(self.calls,1)
        b=self.make(self.fail);rr=await b.pvmbg_web();self.assertEqual(rr['pvmbg_web_earthquake']['cache']['hit'],'disk');self.assertEqual(self.calls,1)
    async def test_stale_restart(self):
        a=self.make(self.good);await a.pvmbg_web()
        with closing(sqlite3.connect(a.disk.path)) as db,db:db.execute('UPDATE snapshots SET saved=saved-1900')
        b=self.make(self.fail);r=await b.pvmbg_web();self.assertEqual(r['pvmbg_web_earthquake']['state'],'stale');self.assertEqual(r['pvmbg_web_earthquake']['upstream_state'],'unavailable');self.assertEqual(self.calls,2)
    async def test_offline_without_snapshot(self):
        a=self.make(self.fail);r=await a.pvmbg_web();self.assertEqual(r['pvmbg_web_earthquake']['state'],'archive');self.assertIsNone(r['pvmbg_web_earthquake']['fetched_at']);self.assertEqual(len(r['pvmbg_web_earthquake']['data']),3);self.assertEqual((await a.magma('earthquake'))['state'],'not_configured')
    async def test_missing_category(self):
        a=self.make(lambda _:httpx.Response(200,headers={'content-type':'text/html'},content=f'<a href="{EQ}">Analisis gempa bumi di Melonguane</a>'.encode()));r=await a.pvmbg_web();self.assertEqual(r['pvmbg_web_earthquake']['state'],'ok');self.assertEqual(r['pvmbg_web_landslide']['state'],'archive');self.assertEqual(r['pvmbg_web_landslide']['upstream_state'],'ok')
    async def test_invalid_response(self):
        a=self.make(lambda _:httpx.Response(200,json={'error':'unexpected'}));r=await a.pvmbg_web();self.assertEqual(r['pvmbg_web_earthquake']['upstream_state'],'invalid_response');self.assertEqual(r['pvmbg_web_earthquake']['state'],'archive')
    async def test_concurrent(self):
        a=self.make(self.good);await asyncio.gather(*[a.pvmbg_web() for _ in range(12)]);self.assertEqual(self.calls,1)
