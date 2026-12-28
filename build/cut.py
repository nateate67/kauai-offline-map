# slice the photo mosaic into webp tiles: Sentinel-2 base, with sharper tiles on top where present
import numpy as np,os,shutil,json
from PIL import Image,ImageFilter
from concurrent.futures import ThreadPoolExecutor
A=np.load('data/s2.npy');D=np.load('data/dem14.npy')
shutil.rmtree('data/s',ignore_errors=True);os.makedirs('data/s')
land=np.asarray(Image.fromarray((D>0).astype('u1')*255).resize((A.shape[1],A.shape[0]),0))>0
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
im=Image.fromarray(B).filter(ImageFilter.UnsharpMask(2.2,90,2));near=np.repeat(np.repeat(a[::16,::16]<1,16,0),16,1)
def cut(z,im,x0,y0,keep=None,q=80):
    J=[(x,y) for y in range(im.height//256) for x in range(im.width//256) if keep is None or keep[y*256:y*256+256,x*256:x*256+256].any()]
    def f(t):im.crop((t[0]*256,t[1]*256,t[0]*256+256,t[1]*256+256)).save(f'data/s/{z}_{x0+t[0]}_{y0+t[1]}.webp',quality=q,method=4)
    with ThreadPoolExecutor(4) as ex:list(ex.map(f,J))
    print(z,len(J),flush=True)
x0,y0=1836,14304
Image.fromarray(B).save('data/base15.jpg',quality=95)
for z in range(15,7,-1):
    cut(z,im,x0,y0,near if z==15 else None)
    # pad to even tile origin, then halve
    px,py=x0%2,y0%2;w=im.width//256+px;h=im.height//256+py;w+=w%2;h+=h%2
    c=Image.new('RGB',(w*256,h*256),tuple(SEA));c.paste(im,(px*256,py*256));im=c.resize((w*128,h*128),Image.LANCZOS);x0//=2;y0//=2
