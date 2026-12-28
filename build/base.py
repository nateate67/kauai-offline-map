# tone the cloud-free Sentinel-2 mosaic
import numpy as np,os,shutil,json
from PIL import Image,ImageFilter
from concurrent.futures import ThreadPoolExecutor
A=np.load('data/s2.npy');from landmask import land_mask
D=land_mask()
land=np.asarray(Image.fromarray(D.astype('u1')*255).resize((A.shape[1],A.shape[0]),0))>0
from scipy.ndimage import distance_transform_edt,binary_dilation
SEA=np.array([0x12,0x40,0x4f])
# lift the shadows, calm the green, and fade open sea into the map background
lut=np.array([min(255,(v/255)**.66*255*1.04) for v in range(256)],'f4')
d=distance_transform_edt(~land[::16,::16])*16*4.43
a=np.asarray(Image.fromarray(np.clip((d-900)/1800,0,1).astype('f4')).resize((A.shape[1],A.shape[0]),2))
B=np.empty_like(A)
for y in range(0,A.shape[0],1024):
    c=lut[A[y:y+1024]];g=c@np.array([.3,.59,.11],'f4');c=g[...,None]+(c-g[...,None])*np.array([.86,.74,.74],'f4')
    k=a[y:y+1024,:,None];B[y:y+1024]=np.clip(c*(1-k)+SEA*k,0,255)
im=Image.fromarray(B).filter(ImageFilter.UnsharpMask(2.2,90,2));im.save('data/base15.jpg',quality=95)
