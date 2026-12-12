"""Pure, bounded normalization of public data. Never infer official alert levels."""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit
from defusedxml import ElementTree as ET

UTC = timezone.utc
MAGMA_HOST = 'vsi.esdm.go.id'
CAP_ROOT = 'https://vsi.esdm.go.id/data/api/public/cap/'
UUID = r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
ATOM = {'a': 'http://www.w3.org/2005/Atom'}
CAP = {'c': 'urn:oasis:names:tc:emergency:cap:1.2'}


def text(value, limit=4000):
    return str(value).strip()[:limit] if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ''


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and not isinstance(value, bool) else None
    except (ValueError, TypeError, OverflowError):
        return None


def coords(lat, lon):
    lat, lon = number(lat), number(lon)
    return (lat, lon) if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180 else (None, None)


def in_region(lat, lon):
    return lat is not None and lon is not None and -11.5 <= lat <= 6.5 and 94.5 <= lon <= 141.5


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return d.astimezone(UTC).isoformat() if d.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def epoch_ms(value):
    try:
        return datetime.fromtimestamp(float(value) / 1000, UTC).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def safe_url(value, hosts):
    if not isinstance(value, str) or len(value) > 1000:
        return None
    try:
        p = urlsplit(value)
        if p.scheme == 'https' and p.hostname in hosts and not p.username and not p.password and p.port in (None, 443):
            return value
    except ValueError:
        pass
    return None


def at(obj, path, default=None):
    if not isinstance(path, str):
        return default
    if path == '' or path == '$':
        return obj
    for key in path.removeprefix('$.').split('.'):
        if isinstance(obj, dict) and key in obj:
            obj = obj[key]
        elif isinstance(obj, list) and key.isdecimal() and int(key) < len(obj):
            obj = obj[int(key)]
        else:
            return default
    return obj


def bmkg(payload, dataset):
    raw = at(payload, 'Infogempa.gempa')
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        raise ValueError('BMKG schema')
    result = []
    for g in raw[:100]:
        if not isinstance(g, dict):
            continue
        parts = text(g.get('Coordinates')).split(',')
        if len(parts) != 2:
            continue
        lat, lon = coords(*parts)
        t = timestamp(g.get('DateTime'))
        mag = number(g.get('Magnitude'))
        if not in_region(lat, lon) or not t or mag is None:
            continue
        depth = number(re.sub(r'\s*km\s*$', '', text(g.get('Kedalaman')), flags=re.I))
        shake = text(g.get('Shakemap'), 100)
        result.append(dict(id=f'bmkg:{t}:{lat}:{lon}', source='BMKG', kind='earthquake', dataset=dataset,
                           title=text(g.get('Wilayah'), 300) or 'Gempabumi', time=t, lat=lat, lon=lon,
                           magnitude=mag, depth_km=depth, felt=text(g.get('Dirasakan')), tsunami=text(g.get('Potensi')),
                           shakemap=shake if re.fullmatch(r'[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.jpg', shake, re.I) else None,
                           url='https://www.bmkg.go.id/gempabumi'))
    if raw and not result:
        raise ValueError('BMKG no valid events')
    return result


def usgs(payload):
    features = at(payload, 'features')
    if not isinstance(features, list):
        raise ValueError('USGS schema')
    result = []
    for f in features[:1000]:
        if not isinstance(f, dict):
            continue
        p, c = f.get('properties'), at(f, 'geometry.coordinates')
        if not isinstance(p, dict) or not isinstance(c, list) or len(c) < 3 or p.get('type') != 'earthquake':
            continue
        lat, lon = coords(c[1], c[0])
        t, mag = epoch_ms(p.get('time')), number(p.get('mag'))
        ident = text(f.get('id'), 120)
        if not in_region(lat, lon) or not t or mag is None or not ident:
            continue
        result.append(dict(id='usgs:'+ident, source='USGS', kind='earthquake', title=text(p.get('place'), 300) or 'Earthquake',
                           time=t, lat=lat, lon=lon, magnitude=mag, depth_km=number(c[2]), mag_type=text(p.get('magType'), 20),
                           mmi=number(p.get('mmi')), felt_count=number(p.get('felt')), reviewed=text(p.get('status'), 40),
                           # USGS tsunami flag is not a tsunami warning; don't translate to one.
                           tsunami_flag=p.get('tsunami') == 1, url=safe_url(p.get('url'), {'earthquake.usgs.gov'})))
    if features and not result and any(isinstance(f, dict) and at(f, 'properties.type') == 'earthquake' for f in features):
        raise ValueError('USGS no valid events')
    return result


def xml_root(raw):
    if len(raw) > 4_000_000 or re.search(br'<!\s*(DOCTYPE|ENTITY)', raw, re.I):
        raise ValueError('XML disallowed')
    return ET.fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)


def cap_key(url):
    url = safe_url(url, {MAGMA_HOST})
    if not url:
        return None
    p = urlsplit(url)
    prefix = '/data/api/public/cap/'
    if not p.path.startswith(prefix) or p.query or p.fragment:
        return None
    key = p.path[len(prefix):]
    return key if re.fullmatch(r'ven/'+UUID+r'|vona/(?:latest/\d{1,10}|[A-Za-z0-9_-]{1,64})', key) else None


def cap_feed(raw):
    root = xml_root(raw)
    if root.tag != '{'+ATOM['a']+'}feed':
        raise ValueError('Atom schema')
    result = []
    for e in root.findall('a:entry', ATOM)[:100]:
        # Never follow arbitrary URLs, even when returned by the feed.
        key = next((k for link in e.findall('a:link', ATOM) if (k := cap_key(link.attrib.get('href')))), None)
        title = text(e.findtext('a:title', namespaces=ATOM), 300)
        if not key or not title:
            continue
        result.append(dict(id='cap:'+key, key=key, source='PVMBG / MAGMA', kind='volcano',
                           notice_type='VEN' if key.startswith('ven/') else 'VONA', title=title,
                           time=timestamp(e.findtext('a:updated', namespaces=ATOM)),
                           description=text(e.findtext('a:summary', namespaces=ATOM)), url=CAP_ROOT+key))
    if root.findall('a:entry', ATOM) and not result:
        raise ValueError('Atom entries unsupported')
    return result


def cap_detail(raw):
    root = xml_root(raw)
    if root.tag != '{'+CAP['c']+'}alert':
        raise ValueError('CAP schema')
    info = next((i for i in root.findall('c:info', CAP) if (i.findtext('c:language', namespaces=CAP) or '').startswith('id')), None)
    if info is None:
        info = root.find('c:info', CAP)
    if info is None:
        raise ValueError('CAP info missing')
    get = lambda e, k: text(e.findtext('c:'+k, namespaces=CAP))
    areas = []
    for a in info.findall('c:area', CAP)[:20]:
        polygons, circles = [], []
        for pg in a.findall('c:polygon', CAP)[:20]:
            points = [coords(*pair.split(',')) for pair in (pg.text or '').split()[:2000] if len(pair.split(',')) == 2]
            if len(points) >= 4 and all(x[0] is not None for x in points) and points[0] == points[-1]:
                polygons.append([[lo, la] for la, lo in points])
        for ci in a.findall('c:circle', CAP)[:20]:
            parts = (ci.text or '').split()
            if len(parts) != 2 or len(parts[0].split(',')) != 2:
                continue
            la, lo = coords(*parts[0].split(',')); radius = number(parts[1])
            if la is not None and radius is not None and 0 < radius <= 1000:
                circles.append({'lat': la, 'lon': lo, 'radius_km': radius})
        areas.append(dict(description=get(a, 'areaDesc'), polygons=polygons, circles=circles))
    params = {get(p, 'valueName'): get(p, 'value') for p in info.findall('c:parameter', CAP)[:40] if get(p, 'valueName') in {
        'notice_number','aviation_color_code','previous_color_code','alert_level','ash_height_m','amplitude_mm','duration_s'}}
    sent, expires = timestamp(get(root, 'sent')), timestamp(get(info, 'expires'))
    return dict(id=get(root, 'identifier'), source='PVMBG / MAGMA', kind='volcano', title=get(info, 'headline'), time=sent,
                status=get(root, 'status'), message_type=get(root, 'msgType'), scope=get(root, 'scope'),
                event=get(info, 'event'), urgency=get(info, 'urgency'), severity=get(info, 'severity'), certainty=get(info, 'certainty'),
                effective=timestamp(get(info, 'effective')), expires=expires,
                validity='expired' if expires and datetime.fromisoformat(expires) <= datetime.now(UTC) else 'not_expired' if expires else 'unknown',
                description=get(info, 'description'), instruction=get(info, 'instruction'), parameters=params, areas=areas,
                url=safe_url(get(info, 'web'), {'magma.esdm.go.id','vsi.esdm.go.id','magma.vsi.esdm.go.id'}))


# Explicit field mapping (no guessing). Map the documented upstream fields, including
# timestamp with timezone and lat/lon separately, then publish only these fields.
PUBLIC_FIELDS = {'id','title','time','lat','lon','magnitude','depth_km','description','instruction','status','url',
                 'tsunami','felt','mmi','mechanism','impact','cause','location','station','image_url','period','unit','value',
                 'notice_number'}
MAGMA_HOSTS = {'vsi.esdm.go.id', 'magma.esdm.go.id', 'magma.vsi.esdm.go.id'}
INDONESIA_OFFSETS = {'WIB': '+07:00', 'WITA': '+08:00', 'WIT': '+09:00'}


def magma_link(value, image=False):
    url = safe_url(value, MAGMA_HOSTS)
    if not url:
        return None
    parsed = urlsplit(url)
    if parsed.fragment:
        return None
    if not parsed.query:
        return url
    if image and parsed.hostname == MAGMA_HOST and re.fullmatch(r'/data/api/public/data-feed/[0-9]+/image', parsed.path):
        if re.fullmatch(r'size=[a-zA-Z0-9_-]{1,24}', parsed.query):
            return url
    return None


def magma_time(value, zone):
    if isinstance(value, str) and isinstance(zone, str) and zone.upper() in INDONESIA_OFFSETS:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}', value):
            value += INDONESIA_OFFSETS[zone.upper()]
    return timestamp(value)


def mapped(payload, spec, kind, *, require_id=False):
    raw = at(payload, spec.get('items_path', ''))
    if spec.get('single') and isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        raise ValueError('MAGMA items_path must point to list')
    fields = spec.get('fields') or {}
    if not isinstance(fields, dict) or not fields.get('title'):
        raise ValueError('MAGMA field mapping missing title')
    result = []
    for i, item in enumerate(raw[:500]):
        if not isinstance(item, dict):
            continue
        row = {k: at(item, path) for k, path in fields.items() if k in PUBLIC_FIELDS}
        title = text(row.get('title'), 300)
        if not title:
            continue
        la, lo = coords(row.get('lat'), row.get('lon'))
        if la is not None and not in_region(la, lo):
            continue
        clean = {k: text(v) for k, v in row.items() if k not in {'lat','lon','magnitude','depth_km','mmi','value','time','url','image_url','id','title'}}
        for k in ('magnitude','depth_km','mmi','value'):
            clean[k] = number(row.get(k))
        for k in ('url','image_url'):
            clean[k] = magma_link(row.get(k), image=k=='image_url')
        if isinstance(row.get('tsunami'), bool):
            clean['tsunami'] = 'Potensi tsunami pada kajian MAGMA: ' + ('ya' if row['tsunami'] else 'tidak')
        report_date = row.get('time')
        if isinstance(report_date, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', report_date):
            clean.update(report_date=report_date, date_label='Tanggal laporan')
        identifier = text(row.get('id'), 120)
        if require_id and not identifier:
            raise ValueError('MAGMA report is missing a stable ID')
        clean.update(id='magma:'+kind+':'+(identifier or str(i)), title=title, kind=kind,
                     source='PVMBG / MAGMA', time=magma_time(row.get('time'), at(item, spec.get('time_zone_path'))),
                     lat=la, lon=lo)
        result.append(clean)
    if raw and not result:
        raise ValueError('MAGMA no valid mapped rows')
    return result


def magma_location(payload):
    data = at(payload, 'data')
    if at(payload, 'success') is not True or not isinstance(data, dict):
        raise ValueError('MAGMA Location Awareness response')
    area = ', '.join(filter(None, (text(data.get(k), 120) for k in ('kab_kota', 'provinsi'))))
    groups = {
        'volcano': ('Gunung api', 'namobj', 'remark'),
        'volcano_advisory': ('Rekomendasi gunung api', 'judul', 'rekomendasi'),
        'ground_movement': ('Kerentanan gerakan tanah', 'unsur', 'keterangan'),
        'earthquake': ('Kawasan rawan gempa', 'kelas', 'namobj'),
        'tsunami': ('Kawasan rawan tsunami', 'kelas', 'namobj'),
    }
    if not any(key in data for key in groups):
        raise ValueError('MAGMA Location Awareness layers missing')
    rows = []
    for key, (label, name, description) in groups.items():
        item = data.get(key)
        if not isinstance(item, dict):
            continue
        title = text(item.get(name), 160)
        rows.append(dict(id=f'magma:lookup:{key}', kind='lookup', source='PVMBG / MAGMA',
                         title=f'{label} · {title}' if title else label,
                         status=area, description=text(item.get(description))))
    return rows


def magma_highlights(payload):
    if not isinstance(payload, dict) or not {'gempa_bumi', 'gerakan_tanah', 'gunung_api'} <= payload.keys():
        raise ValueError('MAGMA Highlights response')
    rows = []
    for key, label in (('gempa_bumi', 'Gempa bumi'), ('gerakan_tanah', 'Gerakan tanah')):
        item = payload.get(key)
        if isinstance(item, dict) and text(item.get('lokasi')):
            rows.append(dict(id=f'magma:summary:{key}', kind='summary', source='PVMBG / MAGMA',
                             title=f'{label} · {text(item["lokasi"], 220)}',
                             description=text(item.get('date'), 120), url=magma_link(item.get('url'))))
    levels = at(payload, 'gunung_api.original')
    for level in levels[:4] if isinstance(levels, list) else []:
        status = text(at(level, 'status'), 80)
        count = number(at(level, 'jumlah'))
        if status and count is not None:
            rows.append(dict(id=f'magma:summary:volcano:{len(rows)}', kind='summary', source='PVMBG / MAGMA',
                             title=f'Aktivitas gunung api · {status}', description=f'{count:g} gunung api pada kategori ini.'))
    return rows
