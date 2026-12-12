"""Synthetic upstream contracts. Never use these as public operational data."""
from datetime import datetime, timedelta, timezone

NOW=datetime.now(timezone.utc)
T=NOW.isoformat()
UUID='674a33b1-f192-46cf-b477-3c91eeed1d74'
BMKG={'Infogempa':{'gempa':{'DateTime':T,'Coordinates':'-6.4,106.8','Magnitude':'5.1','Kedalaman':'24 km','Wilayah':'UJI: Gempa simulasi Jawa','Potensi':'TIDAK BERPOTENSI TSUNAMI','Dirasakan':'II-III MMI (uji)','Shakemap':'20261212000000.mmi.jpg'}}}
# Shakemap filenames may contain an additional .mmi suffix.
USGS={'type':'FeatureCollection','features':[{'id':f'fixture{i}','type':'Feature','properties':{'type':'earthquake','mag':m,'place':f'UJI: Episenter {i}','time':int((NOW-timedelta(hours=i*6+1)).timestamp()*1000),'status':'reviewed','magType':'mb','url':f'https://earthquake.usgs.gov/earthquakes/eventpage/fixture{i}','tsunami':0},'geometry':{'type':'Point','coordinates':[96.0+(i*3.4)%43,-8+(i*1.3)%12,10+i*14]}} for i,m in enumerate([4.6,3.8,5.5,3.1,4.8,6.1,4.4,3.4,5.0,4.7,2.9,4.2,3.9,4.5,5.1,3.0,3.8,4.1,4.0,3.4,4.2,4.9,5.4,3.8,4.1,4.2,3.8,3.1]) ]}
FEED=f'''<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Fixture only</title><entry><id>urn:magma:ven:{UUID}</id><title>UJI: Ibu — Volcanic Eruption — Level II (Waspada)</title><updated>{T}</updated><link rel="alternate" type="application/xml" href="https://vsi.esdm.go.id/data/api/public/cap/ven/{UUID}"/><summary>Contoh kontrak uji, bukan kejadian nyata.</summary></entry></feed>'''.encode()
CAP=f'''<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><identifier>{UUID}</identifier><sent>{T}</sent><status>Actual</status><msgType>Alert</msgType><scope>Public</scope><info><language>id-ID</language><event>Volcanic Eruption</event><urgency>Expected</urgency><severity>Severe</severity><certainty>Observed</certainty><expires>2001-01-01T00:00:00+00:00</expires><headline>UJI: Ibu — contoh CAP</headline><description>Hanya untuk uji.</description><instruction>Ikuti arahan resmi. Ini fixture.</instruction><web>https://magma.esdm.go.id</web><parameter><valueName>alert_level</valueName><value>Level II (Waspada)</value></parameter><area><areaDesc>Uji</areaDesc><polygon>1.47,127.61 1.51,127.61 1.51,127.65 1.47,127.61</polygon><circle>1.49,127.63 2</circle></area></info></alert>'''.encode()
MAPPING={'items_path':'data.items','fields':{'id':'uuid','title':'judul','time':'waktu','lat':'lat','lon':'lon','magnitude':'mag','depth_km':'depth','description':'ringkasan','instruction':'rekomendasi','station':'stasiun','image_url':'gambar'},'public_display':True,'params':{}}

def magma_response(name):
    return {'data':{'items':[{'uuid':name+'-1','judul':'UJI: '+name,'waktu':T,'lat':-7.2,'lon':110.3,'mag':5.2 if name=='earthquake' else None,'depth':16 if name=='earthquake' else None,'ringkasan':'Data kontrak sintetis, bukan laporan resmi.','rekomendasi':'Contoh rekomendasi untuk pengujian.','stasiun':'Stasiun uji' if name=='seismic' else '', 'gambar':'https://vsi.esdm.go.id/data/api/public/test-image.png' if name=='seismic' else None,'private_field':'must never leak'}]}}

BMKG_URLS = {
    "bmkg_autogempa_url": "https://www.bmkg.go.id/publik/gempa",
    "bmkg_terkini_url": "https://www.bmkg.go.id/publik/gempa/m5",
    "bmkg_dirasakan_url": "https://www.bmkg.go.id/publik/gempa/dirasakan",
}
