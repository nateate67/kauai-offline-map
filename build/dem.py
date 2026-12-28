import shutil,numpy as np,rasterio,math,os,sys
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from PIL import Image
U=['/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/%s/USGS_13_%s.tif'%(k,k) for k in('n23w160','n22w160')]
E=20037508.342789244;shutil.rmtree('data/t',ignore_errors=True);os.makedirs('data/t');tot=0
for Z in range(9,15):
    n=2**Z;tx=lambda l:int((l+180)/360*n);ty=lambda la:int((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*n)
    x0,x1,y0,y1=tx(-159.82),tx(-159.26),ty(22.26),ty(21.84);R=2*E/n/256
    A=None
    for u in U:
        with rasterio.open(u) as d:
            a=WarpedVRT(d,crs='EPSG:3857',transform=from_origin(-E+x0*256*R,E-y0*256*R,R,R),width=(x1-x0+1)*256,height=(y1-y0+1)*256,resampling=rasterio.enums.Resampling.average if Z<13 else rasterio.enums.Resampling.bilinear,src_nodata=d.nodata,nodata=0,warp_mem_limit=512).read(1)
        a=np.where(np.isfinite(a)&(a>0)&(a<2000),a,0)
        A=a if A is None else np.maximum(A,a)
    a=A
    if Z==14:np.save('data/dem14.npy',a.astype('f4'));print('max',a.max(),x0,y0)
    v=np.round((a+32768)*4)/4  # quarter-metre steps
    rgb=np.stack([v//256,v%256//1,v%1*256],-1).astype(np.uint8)
    for y in range(y0,y1+1):
        for x in range(x0,x1+1):
            t=rgb[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]
            if Z>10 and not a[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256].any(): continue
            f=f'data/t/{Z}_{x}_{y}.webp';Image.fromarray(t).save(f,lossless=True,method=4);tot+=os.path.getsize(f)
print('MB',tot/1e6)
