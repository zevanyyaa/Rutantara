import asyncio
import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
from pydantic import SecretStr
from app.domain.geohazard import normalize as n
from app.domain.geohazard.service import GeoService, FeedError, official_path
from app.domain.geohazard.magma_sync import sync_magma
from fixtures import BMKG_URLS, BMKG, USGS, FEED, CAP, UUID, MAPPING, magma_response


class ParserTests(unittest.TestCase):
    def test_bmkg_lat_lon_and_text(self):
        g=n.bmkg(BMKG,'latest')[0]
        self.assertEqual((g['lat'],g['lon']),(-6.4,106.8));self.assertEqual(g['magnitude'],5.1)
        self.assertEqual(g['tsunami'],'TIDAK BERPOTENSI TSUNAMI');self.assertTrue(g['shakemap'].endswith('.mmi.jpg'))
    def test_ingestion_iso_time(self):
        from app.utils.timeutil import parse_bmkg_datetime
        self.assertEqual(parse_bmkg_datetime('2026-12-01T07:39:00+08:00').isoformat(),'2026-11-30T23:39:00+00:00')
        self.assertEqual(parse_bmkg_datetime('2026-12-01 07:39:00').isoformat(),'2026-12-01T00:39:00+00:00')
    def test_csv_safety_and_zero_depth(self):
        from app.utils.csv_stream import _row
        row=_row(SimpleNamespace(lat=-6.4,lon=106.8,kedalaman_km=0,lokasi='=malicious()'))
        self.assertEqual(row[3],'-6.4');self.assertEqual(row[5],'0');self.assertEqual(row[9],"'=malicious()")
    def test_bmkg_list(self):
        self.assertEqual(len(n.bmkg({'Infogempa':{'gempa':[BMKG['Infogempa']['gempa']]}},'felt')),1)
    def test_bmkg_bad_coords(self):
        b=copy.deepcopy(BMKG);b['Infogempa']['gempa']['Coordinates']='106.8,-6.4'
        with self.assertRaises(ValueError):n.bmkg(b,'latest')
    def test_bmkg_unknown_schema(self):
        with self.assertRaises(ValueError):n.bmkg({'error':'missing'},'latest')
    def test_usgs_order_depth(self):
        g=n.usgs(USGS)[0];self.assertEqual((g['lat'],g['lon'],g['depth_km']),(-8,96,10))
    def test_usgs_non_earthquake(self):
        b=copy.deepcopy(USGS);b['features']=[b['features'][0]];b['features'][0]['properties']['type']='explosion'
        self.assertEqual(n.usgs(b),[])
    def test_usgs_nan_mag(self):
        b=copy.deepcopy(USGS);b['features']=[b['features'][0]];b['features'][0]['properties']['mag']='NaN'
        with self.assertRaises(ValueError):n.usgs(b)
    def test_atom_feed(self):
        self.assertEqual(n.cap_feed(FEED)[0]['key'],'ven/'+UUID)
    def test_untrusted_cap_url(self):
        for u in ['https://example.com/data/api/public/cap/ven/'+UUID,'https://vsi.esdm.go.id@evil.test/data/api/public/cap/ven/'+UUID,'https://vsi.esdm.go.id/data/api/public/cap/ven/'+UUID+'?token=x']:
            self.assertIsNone(n.cap_key(u))
    def test_cap_area_and_expiry(self):
        g=n.cap_detail(CAP);self.assertEqual(g['validity'],'expired');self.assertEqual(g['areas'][0]['polygons'][0][0],[127.61,1.47]);self.assertEqual(g['areas'][0]['circles'][0]['radius_km'],2)
    def test_cap_xml_dtd(self):
        with self.assertRaises(ValueError):n.xml_root(b'<!DOCTYPE a [<!ENTITY e "x">]><a>&e;</a>')
        with self.assertRaises(ValueError):n.xml_root('<?xml version="1.0"?><!DOCTYPE a [<!ENTITY e "x">]><a>&e;</a>'.encode('utf-16'))
    def test_mapped_allowlist(self):
        r=n.mapped(magma_response('earthquake'),MAPPING,'earthquake')[0];self.assertEqual(r['magnitude'],5.2);self.assertNotIn('private_field',r);self.assertEqual(r['source'],'PVMBG / MAGMA')
    def test_bad_mapping(self):
        with self.assertRaises(ValueError):n.mapped({'wrong':[]},MAPPING,'earthquake')
    def test_timestamp_timezone_required(self):
        self.assertIsNone(n.timestamp('2026-12-01T01:00:00'));self.assertEqual(n.timestamp('2026-12-01T07:39:00+08:00'),'2026-11-30T23:39:00+00:00')
    def test_official_path_allowlist(self):
        for p in ['https://evil.test','/data/api/../private','/data/api/x?token=x','/data/api//x','/data/api/%2e%2e']:
            with self.assertRaises(FeedError):official_path(p)
        self.assertEqual(official_path('/data/api/public/test'),'https://vsi.esdm.go.id/data/api/public/test')


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup)
        self.cfg=Path(self.dir.name)/'magma.json'
        self.settings=SimpleNamespace(**BMKG_URLS,magma_config_path=str(self.cfg),data_dir=Path(self.dir.name),magma_bearer_token=SecretStr(''),magma_secret_key=SecretStr('test-secret-only'),magma_app_id='test-app')
        self.requests=[];self.fail=False;self.login_count=0
    def mock(self,req):
        self.requests.append(req);host=req.url.host;path=req.url.path
        if self.fail:return httpx.Response(503)
        if host=='geologi.esdm.go.id':
            from test_pvmbg_web import HTML
            self.assertNotIn('authorization',req.headers)
            return httpx.Response(200,content=HTML,headers={'content-type':'text/html'})
        if host=='www.bmkg.go.id':return httpx.Response(200,json=BMKG)
        if host=='earthquake.usgs.gov':return httpx.Response(200,json=USGS)
        if host=='www.seismicportal.eu':return httpx.Response(200,content=b'#EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName\nfixture|2026-12-11T00:00:00|-6.4|106.8|20|EMSC|RTS|||mb|4.2|EMSC|UJI: EMSC')
        if host=='service.earthscope.org':return httpx.Response(200,content=b'#Network|Station|Latitude|Longitude|Elevation|SiteName|StartTime|EndTime\nZZ|TEST|-6.4|106.8|10|UJI: metadata|2000-01-01T00:00:00|')
        if path.endswith('/cap/feed'):return httpx.Response(200,content=FEED)
        if '/cap/ven/' in path:return httpx.Response(200,content=CAP)
        if path.endswith('/mock-login'):
            self.login_count+=1;self.assertEqual(json.loads(req.content),{'app':'test-app','secret':'test-secret-only'});return httpx.Response(200,json={'data':{'token':'fake-bearer','ttl':300}})
        if path.endswith('/mock-wms'):return httpx.Response(200,content=b'\x89PNG\r\n\x1a\nfixture',headers={'content-type':'image/png'})
        if path.endswith('/mock-lookup'):
            self.assertNotIn('authorization',req.headers);return httpx.Response(200,json=magma_response('lookup'))
        if path.endswith('/test-image.png'):return httpx.Response(200,content=b'\x89PNG\r\n\x1a\nfixture',headers={'content-type':'image/png'})
        if host=='cdn.bmkg.go.id':return httpx.Response(200,content=b'\xff\xd8\xfffixture',headers={'content-type':'image/jpeg'})
        if '/mock-' in path:
            self.assertEqual(req.headers.get('authorization'),'Bearer fake-bearer');return httpx.Response(200,json=magma_response(path.split('mock-')[-1]))
        return httpx.Response(404)
    def svc(self,config=None):
        if config is not None:self.cfg.write_text(json.dumps(config))
        return GeoService(self.settings,transport=httpx.MockTransport(self.mock))
    def config(self):
        return {'login':{'path':'/data/api/mock-login','token_path':'data.token','expires_in_path':'data.ttl','body':{'app':'$APP_ID','secret':'$SECRET_KEY'}},'endpoints':{k:{**MAPPING,'path':'/data/api/mock-'+k} for k in ['earthquake','landslide','seismic','volcano','summary']},'wms':{'path':'/data/api/public/mock-wms','layers':[{'id':'krb','name':'namespace:krb','label':'Fixture WMS'}]},'lookup':{**MAPPING,'path':'/data/api/public/mock-lookup','params':{'lat':'latitude','lon':'longitude'}}}
    async def test_dashboard_unconfigured(self):
        s=self.svc();r=await s.dashboard();self.assertEqual(r['feeds']['magma_earthquake']['state'],'not_configured');self.assertEqual(r['feeds']['usgs']['state'],'ok');self.assertEqual(r['feeds']['magma_cap']['state'],'ok');self.assertEqual(len(self.requests),8);self.assertEqual(r['feeds']['pvmbg_web_earthquake']['state'],'ok')
    async def test_dashboard_auth_and_single_login(self):
        s = self.svc(self.config())
        assert (await s.dashboard())['feeds']['magma_earthquake']['state'] == 'loading'
        assert self.login_count == 0
        await sync_magma(s)
        calls = len(self.requests)
        r = await s.dashboard()
        assert all(f['state'] == 'ok' for f in r['feeds'].values())
        assert len(self.requests) == calls
        assert self.login_count == 1
        assert 'fake-bearer' not in json.dumps(r)
        assert 'test-secret-only' not in json.dumps(r)
    async def test_cache_singleflight(self):
        s=self.svc();await asyncio.gather(*[s.bmkg('latest') for _ in range(12)]);self.assertEqual(len(self.requests),1)
    async def test_stale_fallback(self):
        s=self.svc();r=await s.usgs();s.entries['usgs']['until']=0;self.fail=True;b=await s.usgs();self.assertEqual(b['state'],'stale');self.assertEqual(r['fetched_at'],b['fetched_at']);self.assertEqual(r['data'],b['data'])
    async def test_stale_max_age(self):
        s=self.svc();await s.usgs();s.entries['usgs']['until']=0;s.entries['usgs']['saved']-=22000;self.fail=True;b=await s.usgs();self.assertEqual(b['state'],'unavailable');self.assertIsNone(b['data'])
    async def test_cap_notice_cache(self):
        s=self.svc();r=await s.cap_notice('ven/'+UUID);self.assertEqual(r['data']['validity'],'expired');await s.cap_notice('ven/'+UUID);self.assertEqual(len(self.requests),1)
    async def test_invalid_cap_path(self):
        s=self.svc();with_error=False
        try:await s.cap_notice('../evil')
        except FeedError:with_error=True
        self.assertTrue(with_error);self.assertFalse(self.requests)
    async def test_lookup_no_bearer_and_param(self):
        s=self.svc(self.config());r=await s.lookup(-6.4,106.8);self.assertEqual(len(r),1);self.assertEqual(self.requests[-1].url.params['latitude'],'-6.4')
    async def test_wms_fixed_params(self):
        s=self.svc(self.config());raw=await s.tile('krb',5,24,15);self.assertTrue(raw.startswith(b'\x89PNG'));p=self.requests[-1].url.params;self.assertEqual(p['layers'],'namespace:krb');self.assertEqual(p['srs'],'EPSG:3857');self.assertNotIn('authorization',self.requests[-1].headers)
        with self.assertRaises(FeedError):await s.tile('unknown',5,24,15)
    async def test_shakemap_filename_and_mime(self):
        s=self.svc();r=await s.shakemap('20261212000000.mmi.jpg');self.assertTrue(r.startswith(b'\xff\xd8\xff'))
        with self.assertRaises(FeedError):await s.shakemap('../secret.jpg')

    async def test_shakemap_uses_bmkg_storage_when_cdn_returns_challenge(self):
        name = '20261212000000.mmi.jpg'
        image = b'\xff\xd8\xfffixture'
        requests = []

        def respond(request):
            requests.append(str(request.url))
            if request.url.host == 'cdn.bmkg.go.id':
                return httpx.Response(403, content=b'<html>challenge</html>', headers={'content-type': 'text/html'})
            return httpx.Response(200, content=image, headers={'content-type': 'image/jpeg'})

        service = GeoService(self.settings, transport=httpx.MockTransport(respond))
        self.assertEqual(await service.shakemap(name), image)
        self.assertEqual(requests, [
            'https://cdn.bmkg.go.id/' + name,
            'https://bmkg-content-inatews.storage.googleapis.com/' + name,
        ])

    async def test_shakemap_rejects_non_jpeg_from_both_sources(self):
        def respond(request):
            return httpx.Response(200, content=b'<html>not a JPEG</html>', headers={'content-type': 'image/jpeg'})

        service = GeoService(self.settings, transport=httpx.MockTransport(respond))
        with self.assertRaises(FeedError) as failure:
            await service.shakemap('20261212000000.mmi.jpg')
        self.assertEqual(failure.exception.state, 'invalid_response')

    async def test_seismic_media_without_token(self):
        s = self.svc(self.config())
        await sync_magma(s)
        r = await s.magma('seismic')
        raw, ct = await s.seismic_image(r['data'][0]['media_id'])
        assert ct == 'image/png'
        assert 'authorization' not in self.requests[-1].headers
    async def test_auth_rejected(self):
        self.settings.magma_bearer_token=SecretStr('invalid')
        c = self.config()
        self.cfg.write_text(json.dumps(c))
        s = GeoService(self.settings, transport=httpx.MockTransport(lambda r: httpx.Response(401)))
        await sync_magma(s)
        r = await s.magma('earthquake')
        assert r['state'] == 'auth_required'
        assert r['data'] is None
    async def test_no_publish_without_approval(self):
        c=self.config();c['endpoints']['earthquake']['public_display']=False;s=self.svc(c);r=await s.magma('earthquake');self.assertEqual(r['state'],'not_configured');self.assertEqual(len(self.requests),0)
    async def test_invalid_json(self):
        s=GeoService(self.settings,transport=httpx.MockTransport(lambda r:httpx.Response(200,content=b'<html>oops</html>')));r=await s.bmkg('latest');self.assertEqual(r['state'],'invalid_response')
    async def test_redirect_not_followed(self):
        calls=[]
        def transport(r):calls.append(r);return httpx.Response(302,headers={'Location':'https://evil.test/collect'})
        s=GeoService(self.settings,transport=httpx.MockTransport(transport));r=await s.bmkg('latest');self.assertEqual(r['state'],'unavailable');self.assertEqual(len(calls),1)

if __name__=='__main__':unittest.main()
