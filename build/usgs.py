# fetch USGS aerial tiles (public domain) at z16 over land and near shore; resumable
import numpy as np,os,urllib.request,time,sys
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import distance_transform_edt
D=np.load('data/dem14.npy')>0;d=distance_transform_edt(~D[::4,::4])*4*8.86   # 64px per z14 tile
os.makedirs('data/u',exist_ok=True);x0,y0=1836*2,14304*2;J=[]
for y in range(43*2):
    for x in range(52*2):
        b=d[y*16:y*16+16,x*16:x*16+16]
        if b.size and b.min()<500 and not os.path.exists(f'data/u/{x0+x}_{y0+y}.jpg'):J.append((x0+x,y0+y))
print('need',len(J),flush=True);bad=[]
def g(t):
    for k in range(4):
        try:
            b=urllib.request.urlopen(f'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/16/{t[1]}/{t[0]}',timeout=30).read()
            open(f'data/u/{t[0]}_{t[1]}.jpg','wb').write(b);return
        except Exception as e:err=e;time.sleep(1+k)
    bad.append((t,str(err)))
with ThreadPoolExecutor(12) as ex:list(ex.map(g,J))
print('failed',len(bad),bad[:3])
