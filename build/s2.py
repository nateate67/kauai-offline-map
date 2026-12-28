import urllib.request,re,rasterio,numpy as np,sys
from concurrent.futures import ThreadPoolExecutor
B='https://sentinel-cogs.s3.us-west-2.amazonaws.com/'
def ls(p):
    x=urllib.request.urlopen(B+f'?list-type=2&delimiter=/&prefix={p}').read().decode();return re.findall('<Prefix>(.*?)</Prefix>',x)[1:]
ms=[(t,y,m) for t in ['DJ','DK'] for y in (2023,2024,2025,2026) for m in range(1,13)]
with ThreadPoolExecutor(16) as ex: r=[s for l in ex.map(lambda a:ls(f'sentinel-s2-l2a-cogs/4/Q/{a[0]}/{a[1]}/{a[2]}/'),ms) for s in l]
print(len(r),r[:3])
from rasterio.warp import transform_bounds
import json
def score(s):
    try:
        with rasterio.open(B+s+'SCL.tif') as d:
            b=transform_bounds('EPSG:4326',d.crs,-159.80,21.86,-159.28,22.24)
            w=d.window(*b); a=d.read(1,window=w,out_shape=(200,260),boundless=True,fill_value=0)
        return s,float((a==0).mean()),float(np.isin(a,(3,8,9,10)).mean())
    except Exception as e: return s,1,str(e)[:80]
with ThreadPoolExecutor(24) as ex: o=list(ex.map(score,r))
json.dump(o,open('data/s2.json','w'))
o=[x for x in o if not isinstance(x[2],str)]
for x in sorted(o,key=lambda x:x[1]+x[2])[:20]:print(x)
