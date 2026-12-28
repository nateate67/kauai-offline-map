import numpy as np,os,shutil
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
A=np.load('data/dem15.npy',mmap_mode='r');D=np.load('data/dem14.npy');shutil.rmtree('data/t15',ignore_errors=True);os.makedirs('data/t15');n=0
def g(t):
    y,x=t;a=np.asarray(A[y*256:y*256+256,x*256:x*256+256]);yy,xx=y*128,x*128
    b=np.asarray(Image.fromarray(np.pad(D,2,'edge')[yy:yy+132,xx:xx+132]).resize((264,264),Image.BICUBIC))[4:260,4:260]
    a=np.where(a>-100,a,b);a=np.where(a>.2,a,0)
    if not a.any():return 0
    v=np.round((a+32768)*4)/4;Image.fromarray(np.stack([v//256,v%256//1,v%1*256],-1).astype('u1')).save(f'data/t15/15_{1836+x}_{14304+y}.webp',lossless=True,method=4);return 1
with ThreadPoolExecutor(2) as ex:print(sum(ex.map(g,[(y,x) for y in range(43) for x in range(52)])))
