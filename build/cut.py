# slice the merged photo mosaic into webp tiles, z16 down to z8
import numpy as np,os,shutil
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import distance_transform_edt
from landmask import land_mask
SEA=(0x12,0x40,0x4f);Image.MAX_IMAGE_PIXELS=None
shutil.rmtree('data/s',ignore_errors=True);os.makedirs('data/s')
A=np.load('data/m16.npy',mmap_mode='r');H,W=A.shape[:2]
d=distance_transform_edt(~land_mask()[::4,::4])*35.4   # 16 cells per z16 tile
def keep(z,x,y,m):
    n=16*2**(16-z);b=d[y*n:y*n+n,x*n:x*n+n];return b.size>0 and b.min()<m
def cut(z,A,x0,y0,m,q):
    J=[(x,y) for y in range(A.shape[0]//256) for x in range(A.shape[1]//256) if m is None or keep(z,x,y,m)]
    def f(t):Image.fromarray(np.asarray(A[t[1]*256:t[1]*256+256,t[0]*256:t[0]*256+256])).save(f'data/s/{z}_{x0+t[0]}_{y0+t[1]}.webp',quality=q,method=4)
    with ThreadPoolExecutor(4) as ex:list(ex.map(f,J))
    print(z,len(J),flush=True)
x0,y0=3672,28608
cut(16,A,x0,y0,650,68)
h=np.empty((H//2,W//2,3),np.uint8)
for y in range(0,H,1024):h[y//2:(y+1024)//2]=np.asarray(Image.fromarray(np.asarray(A[y:y+1024])).resize((W//2,min(1024,H-y)//2),Image.BOX))
x0//=2;y0//=2;im=Image.fromarray(h)
for z in range(15,7,-1):
    cut(z,np.asarray(im),x0,y0,2900 if z==15 else None,78)
    px,py=x0%2,y0%2;w=im.width//256+px;h=im.height//256+py;w+=w%2;h+=h%2
    c=Image.new('RGB',(w*256,h*256),SEA);c.paste(im,(px*256,py*256));im=c.resize((w*128,h*128),Image.LANCZOS);x0//=2;y0//=2
