import json,sys,time,urllib.request,urllib.parse,os
out=sys.argv[1]
W,S,E,N=139.68,35.605,139.83,35.735
EP=['https://overpass-api.de/api/interpreter']
def get(name,q):
    p=f'{out}/{name}.json'
    if os.path.exists(p): return
    for k in range(8):
        try:
            r=urllib.request.Request(EP[k%len(EP)],data=urllib.parse.urlencode({'data':q}).encode(),headers={'Accept-Encoding':'gzip','User-Agent':'osm-3d-city-builder/1.0'})
            b=urllib.request.urlopen(r,timeout=300).read()
            import gzip
            wire=len(b)
            if b[:2]==b'\x1f\x8b': b=gzip.decompress(b)
            d=json.loads(b)
            if 'remark' in d and 'error' in d['remark']: raise Exception(d['remark'])
            open(p,'wb').write(b); print(name,'wire',wire//1000,'KB raw',len(b)//1000,'KB',len(d['elements']),flush=True); time.sleep(3); return
        except Exception as e:
            print(name,'retry',str(e)[:150],flush=True); time.sleep(20+15*k)
    print('FAILED',name,flush=True)
bb=f'{S},{W},{N},{E}'
H='[out:json][timeout:250][maxsize:1000000000]'
get('water',f'{H}[bbox:{bb}];(way[natural=water];relation[natural=water];way[natural=coastline];way[waterway=riverbank];);out tags geom;')
get('green',f'{H}[bbox:{bb}];(way[leisure~"^(park|garden|golf_course|pitch)$"];relation[leisure~"^(park|garden)$"];way[landuse~"^(grass|forest|cemetery|recreation_ground)$"];relation[landuse~"^(grass|forest|cemetery)$"];way[natural=wood];relation[natural=wood];);out tags geom;')
get('roads',f'{H}[bbox:{bb}];way[highway~"^(motorway|trunk|primary|secondary|tertiary|motorway_link|trunk_link)$"];out tags geom;')
get('rail',f'{H}[bbox:{bb}];way[railway~"^(rail|monorail|light_rail|subway)$"][!service];out tags geom;')
# 複数の輪でできた形（中庭のある建物・お堀・大きな公園）は、輪の中身ごと取る
get('rel_b',f'{H}[bbox:{bb}];(relation[building][type=multipolygon];relation["building:part"][type=multipolygon];);out body geom;')
get('rel_water',f'{H}[bbox:{bb}];relation[natural=water];out body geom;')
get('rel_green',f'{H}[bbox:{bb}];(relation[leisure~"^(park|garden)$"];relation[landuse~"^(grass|forest|cemetery)$"];relation[natural=wood];);out body geom;')
n=5
for i in range(n):
  for j in range(n):
    b=f'{S+(N-S)*i/n:.5f},{W+(E-W)*j/n:.5f},{S+(N-S)*(i+1)/n:.5f},{W+(E-W)*(j+1)/n:.5f}'
    get(f'b_{i}_{j}',f'{H}[bbox:{b}];(way[building];relation[building];way["building:part"];relation["building:part"];);out tags geom;')
print('ALL DONE')
