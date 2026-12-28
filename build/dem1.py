# sharper terrain: USGS 1 m lidar ground model -> z15 elevation tiles (4.4 m)
import numpy as np,rasterio,math,os,re,urllib.request
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from concurrent.futures import ThreadPoolExecutor
B='https://prd-tnm.s3.amazonaws.com/';x=urllib.request.urlopen(B+'?prefix=StagedProducts/Elevation/1m/Projects/HI_FEMAR9Kauai_2019_D19/TIFF/').read().decode()
K=[k for k in re.findall('<Key>(.*?)</Key>',x) if k.endswith('.tif')]
E=20037508.342789244;R=2*E/2**15/256;W,H=52*256,43*256;T=from_origin(-E+1836*256*R,E-14304*256*R,R,R)
from rasterio.enums import Resampling as S
def g(k):
    with rasterio.open('/vsicurl/'+B+k,OVERVIEW_LEVEL=0) as d:
        with WarpedVRT(d,crs='EPSG:3857',transform=T,width=W,height=H,resampling=S.average,nodata=-999999) as v:
            from rasterio.warp import transform_bounds
            b=transform_bounds(d.crs,'EPSG:3857',*d.bounds);c0=max(0,int((b[0]+E)/R-1836*256)-2);c1=min(W,int((b[2]+E)/R-1836*256)+3);r0=max(0,int((E-b[3])/R-14304*256)-2);r1=min(H,int((E-b[1])/R-14304*256)+3)
            return r0,c0,v.read(1,window=((r0,r1),(c0,c1)))
if __name__=='__main__':
    O=np.full((H,W),-1e6,'f4')
    with ThreadPoolExecutor(8) as ex:
        for r,c,a in ex.map(g,K):s=O[r:r+a.shape[0],c:c+a.shape[1]];np.maximum(s,np.where(a>-100,a,-1e6),out=s)
    np.save('data/dem15.npy',O);print('cover',(O>-100).mean(),O.max())
