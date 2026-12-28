import rasterio,numpy as np,sys
from concurrent.futures import ThreadPoolExecutor
from rasterio.warp import transform_bounds
from PIL import Image
L=open('data/nl.txt').read().split();C='/vsicurl/https://chs.coast.noaa.gov/htdata/raster7/imagery/HI_NAIP_2021_9668/'
def g(f):
    try:
        with rasterio.open(C+f) as d:return f,d.bounds,d.read([1,2,3],out_shape=(3,d.height//32,d.width//32))
    except Exception as e:return f,None,str(e)
with ThreadPoolExecutor(6) as ex:R=list(ex.map(g,L))
R=[r for r in R if r[1]];x0=min(r[1].left for r in R);y1=max(r[1].top for r in R);x1=max(r[1].right for r in R);y0=min(r[1].bottom for r in R);k=19.2
print(len(R),x0,y0,x1,y1)
O=np.zeros((int((y1-y0)/k)+2,int((x1-x0)/k)+2,3),'u1');P=O.copy()
for f,b,a in sorted(R,key=lambda r:r[0][-12:]):
    a=a.transpose(1,2,0);y=int((y1-b.top)/k);x=int((b.left-x0)/k)
    for T,first in((O,False),(P,True)):
        s=T[y:y+a.shape[0],x:x+a.shape[1]];m=a.any(-1)
        if first:m&=~s.any(-1)
        s[m]=a[m]
h=Image.fromarray(np.vstack([O,P]));h.thumbnail((1500,2400));h.save('/tmp/n.jpg')
