# median composite of clearest Sentinel-2 scenes on a z15 web-mercator grid
import json,numpy as np,rasterio
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.windows import Window
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
import math
B='https://sentinel-cogs.s3.us-west-2.amazonaws.com/'
o=[x for x in json.load(open('data/s2.json')) if not isinstance(x[2],str) and x[1]<.01]
S=[x[0] for x in sorted(o,key=lambda x:x[2])[:7]]
Z=15;n=2**Z;TX0,TX1=int((-159.82+180)/360*n),int((-159.26+180)/360*n)
ty=lambda la:int((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*n)
TY0,TY1=ty(22.26),ty(21.84)
E=20037508.342789244;R=2*E/n/256
W,H=(TX1-TX0+1)*256,(TY1-TY0+1)*256
T=from_origin(-E+TX0*256*R,E-TY0*256*R,R,R)
def strip(y):
    h=min(1024,H-y);fr=[]
    for s in S:
        with rasterio.open(B+s+'TCI.tif') as d,rasterio.open(B+s+'SCL.tif') as c:
            a=WarpedVRT(d,crs='EPSG:3857',transform=T,width=W,height=H,resampling=rasterio.enums.Resampling.cubic).read(window=Window(0,y,W,h))
            m=WarpedVRT(c,crs='EPSG:3857',transform=T,width=W,height=H).read(1,window=Window(0,y,W,h))
        fr.append(np.ma.array(a,mask=np.broadcast_to(np.isin(m,(0,1,3,8,9,10)),a.shape)))
    # fallback to plain median where every scene is masked
    x=np.stack([f.data for f in fr]);k=np.stack([f.mask for f in fr])
    out=np.empty(x.shape[1:],np.uint8)
    f=x.astype(np.float32);f[k]=np.nan
    import warnings;warnings.simplefilter('ignore')
    for i in range(0,W,1024):
        q=np.nanmedian(f[...,i:i+1024],0);p=np.median(x[...,i:i+1024],0)
        out[...,i:i+1024]=np.where(np.isnan(q),p,q)
    return y,out
if __name__=='__main__':
    print(S,W,H,TX0,TX1,TY0,TY1)
    A=np.zeros((3,H,W),np.uint8)
    with ProcessPoolExecutor(4) as ex:
        for y,o in ex.map(strip,range(0,H,1024)):A[:,y:y+o.shape[1]]=o
    np.save('data/s2.npy',A.transpose(1,2,0));Image.fromarray(A.transpose(1,2,0)[::12,::12]).save('data/s2.jpg')
