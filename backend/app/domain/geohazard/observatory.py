"""Public FDSN adapters and conservative cross-catalog comparison.
Station metadata is not waveform data or real-time station availability.
"""
from __future__ import annotations

import math
import re
from bisect import bisect_left, bisect_right
from datetime import datetime
from . import normalize as n

STATION_QUERY = 'https://service.earthscope.org/fdsnws/station/1/query'
BBOX = dict(minlatitude=-11.5,maxlatitude=6.5,minlongitude=94.5,maxlongitude=141.5)


def utc(value):
    # FDSN event/station timestamps are UTC, even without a timezone suffix.
    if not isinstance(value,str) or not value: return None
    return n.timestamp(value if re.search(r'(?:Z|[+-]\d\d:\d\d)$',value) else value+'Z')


def station_text(raw):
    rows={}; seen=0
    for line in raw.decode('utf-8-sig').splitlines():
        if not line.strip() or line.startswith('#'):continue
        seen+=1
        cols=line.split('|')
        if len(cols)<8: continue
        net,sta,lat,lon,elev,site,start,end=cols[:8]
        lat,lon=n.coords(lat,lon)
        if not n.in_region(lat,lon) or not re.fullmatch(r'[A-Za-z0-9_-]{1,12}',net) or not re.fullmatch(r'[A-Za-z0-9_-]{1,16}',sta):continue
        row=dict(id=net+'.'+sta,network=net,station=sta,lat=lat,lon=lon,elevation_m=n.number(elev),title=n.text(site,200),start=utc(start),end=utc(end))
        old=rows.get(row['id'])
        if not old or (row['start'] or '')>(old['start'] or ''):rows[row['id']]=row
    if seen and not rows:raise ValueError('FDSN station no valid metadata')
    return sorted(rows.values(),key=lambda g:g['id'])[:2000]


def haversine(a,b):
    dlat=math.radians(b['lat']-a['lat']);dlon=math.radians(b['lon']-a['lon'])
    h=math.sin(dlat/2)**2+math.cos(math.radians(a['lat']))*math.cos(math.radians(b['lat']))*math.sin(dlon/2)**2
    return 12742*math.asin(math.sqrt(min(1,max(0,h))))


def compare(left,right):
    """Match only mutually unambiguous candidates. Not an official association."""
    def usable(rows):
        out=[];seen=set()
        for row in rows:
            try:
                if row['id'] in seen or not n.in_region(row['lat'],row['lon']) or n.number(row['magnitude']) is None:continue
                ts=datetime.fromisoformat(row['time']).timestamp()
                seen.add(row['id']);out.append((ts,row))
            except (KeyError,ValueError,TypeError):continue
        return sorted(out,key=lambda v:v[0])
    a,b=usable(left),usable(right);times=[t for t,_ in b];matches={};rev={}
    for i,(t,x) in enumerate(a):
        for j in range(bisect_left(times,t-45),bisect_right(times,t+45)):
            bt,y=b[j];dm=abs(x['magnitude']-y['magnitude']);dist=haversine(x,y)
            if dm<=0.6+1e-9 and dist<=60:
                matches.setdefault(i,[]).append((j,abs(t-bt),dist,dm));rev.setdefault(j,[]).append(i)
    pairs=[]; ambiguous=0
    for i, candidates in matches.items():
        if len(candidates)!=1:ambiguous+=1;continue
        j,dt,dist,dm=candidates[0]
        if len(rev[j])!=1:ambiguous+=1;continue
        x,y=a[i][1],b[j][1]
        pairs.append(dict(left=x,right=y,delta_seconds=round(dt,1),delta_km=round(dist,1),delta_magnitude=round(dm,2),
                          delta_depth_km=round(abs(x['depth_km']-y['depth_km']),1) if x.get('depth_km') is not None and y.get('depth_km') is not None else None))
    pairs.sort(key=lambda p:p['left']['time'],reverse=True)
    return dict(left_count=len(a),right_count=len(b),matched=len(pairs),ambiguous_left=ambiguous,unmatched_left=len(a)-len(pairs),
                pairs=pairs[:100],method={'time_seconds':45,'distance_km':60,'magnitude_delta':0.6,'max_pairs_display':100},
                note='Kandidat korelasi, bukan asosiasi resmi; perbedaan jenis magnitudo dan cakupan katalog memengaruhi hasil.')


def usgs_detail(obj):
    if not isinstance(obj,dict) or obj.get('type')!='Feature':raise ValueError('USGS detail schema')
    rows=n.usgs({'features':[obj]})
    if not rows:raise ValueError('USGS detail outside region or invalid')
    props=obj['properties'];g=rows[0];products=props.get('products') or {};out=[]
    if not isinstance(products,dict):raise ValueError('USGS products schema')
    for key,label in [('shakemap','ShakeMap'),('dyfi','Did You Feel It?'),('pager','PAGER'),('moment-tensor','Moment tensor'),('focal-mechanism','Focal mechanism'),('finite-fault','Finite fault')]:
        items=products.get(key)
        if not isinstance(items,list):continue
        valid=[p for p in items if isinstance(p,dict) and p.get('status')!='DELETE']
        if not valid:continue
        p=valid[0]
        out.append(dict(type=key,label=label,source=n.text(p.get('source'),40),updated=n.epoch_ms(p.get('updateTime')),
                        url=g.get('url')))
    return dict(event=g,products=out,reviewed=g.get('reviewed'),updated=n.epoch_ms(props.get('updated')),
                alert=n.text(props.get('alert'),20),note='Produk analisis USGS, jika tersedia. PAGER bukan status peringatan resmi Indonesia.')
