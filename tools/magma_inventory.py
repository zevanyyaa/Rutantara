"""Inspect a MAGMA Postman collection offline. Output methods, paths, field paths only.
Usage: python tools/magma_inventory.py collection.json --out magma_inventory.json
This does not call upstream or read/use the auth secret values.
"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def field_paths(obj, prefix='', depth=0):
    if depth>7:return []
    if isinstance(obj,dict):
        out=[]
        for key,val in list(obj.items())[:150]:
            if re.search(r'(?i)(secret|password|authorization|credential|api[_-]?key|refresh[_-]?token)',str(key)):
                continue
            path=f'{prefix}.{key}' if prefix else str(key)
            out.append(path);out.extend(field_paths(val,path,depth+1))
        return out
    if isinstance(obj,list) and obj:return field_paths(obj[0],prefix+'.0' if prefix else '0',depth+1)
    return []


def walk(items, parents=()):
    for item in items:
        if not isinstance(item,dict):continue
        name=str(item.get('name','Unnamed'))[:180]
        if isinstance(item.get('item'),list):
            yield from walk(item['item'],parents+(name,));continue
        r=item.get('request')
        if not isinstance(r,dict):continue
        raw=r.get('url');raw=raw.get('raw','') if isinstance(raw,dict) else raw
        if not isinstance(raw,str):continue
        # Only retain official API paths or templated paths, never query values/credentials.
        raw=raw.split('?',1)[0].split('#',1)[0]
        if raw.startswith('https://vsi.esdm.go.id/data/api/'):
            path=urlsplit(raw).path
        elif raw.startswith('{{'):
            path=re.sub(r'^\{\{[^}]+\}\}', '{{base}}', raw)
        else:continue
        if re.search(r'(?i)eyJ[A-Za-z0-9_-]{10,}|[A-Za-z0-9_-]{90,}',path):continue
        # Do not publish query params or example values; only example JSON field names.
        fields=set()
        for response in item.get('response',[])[:4]:
            if not isinstance(response,dict):continue
            body=response.get('body')
            if isinstance(body,str) and len(body)<2_000_000:
                try:fields.update(field_paths(json.loads(body)))
                except ValueError:pass
        yield {'name':' > '.join((*parents,name)),'method':str(r.get('method','GET')).upper(),'path':path,'response_field_paths':sorted(fields)[:500]}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('collection',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
    if a.collection.stat().st_size>50_000_000:raise SystemExit('Collection terlalu besar')
    obj=json.loads(a.collection.read_text(encoding='utf-8-sig'));rows=list(walk(obj.get('item',[])));result=json.dumps(rows,ensure_ascii=False,indent=2)
    if a.out:a.out.write_text(result,encoding='utf-8');print(f'{len(rows)} endpoint tercatat ke {a.out}')
    else:print(result)

if __name__=='__main__':main()
