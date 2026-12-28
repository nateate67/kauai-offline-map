# 2013 USACE coastal lidar -> 1 m grids: highest return, building-class height, bare ground
import sys;sys.path=[p for p in sys.path if p]
import numpy as np,laspy,urllib.request,re,io,time,os
from multiprocessing import Pool
B='https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/'
X0,Y1,W,H=417000,2460200,54600,43600
def go(k):
    for t in range(4):
        try:b=urllib.request.urlopen(B+k,timeout=120).read();break
        except Exception as e:time.sleep(2)
    else:return k,None
    l=laspy.read(io.BytesIO(b));x=((np.asarray(l.x)-X0)).astype('i4');y=((Y1-np.asarray(l.y))).astype('i4');z=np.asarray(l.z,'f4');c=np.asarray(l.classification)
    ok=(x>=0)&(y>=0)&(x<W)&(y<H)&(c!=7)&(c!=18);x,y,z,c=x[ok],y[ok],z[ok],c[ok]
    if not len(x):return k,0
    a,b_=x.min(),y.min();w,h=x.max()-a+1,y.max()-b_+1
    top=np.full((h,w),-99,'f4');np.maximum.at(top,(y-b_,x-a),z)
    g=np.full((h,w),999,'f4');m=c==2;np.minimum.at(g,(y[m]-b_,x[m]-a),z[m])
    np.savez(f'data/ld/{os.path.basename(k)[:-9]}.npz',a=a,b=b_,top=top,g=g)
    return k,np.unique(c,return_counts=True)
if __name__=='__main__':
    os.makedirs('data/ld',exist_ok=True)
    x=urllib.request.urlopen(B+'?list-type=2&prefix=laz/geoid12b/5013/&max-keys=1000').read().decode()
    ks=[k for k in re.findall('<Key>(.*?)</Key>',x) if k.endswith('.copc.laz') and not os.path.exists(f'data/ld/{os.path.basename(k)[:-9]}.npz')]
    from collections import Counter
    C=Counter();n=0;t=time.time()
    with Pool(4) as p:
        for k,r in p.imap_unordered(go,ks):
            n+=1
            if r is None:print('fail',k)
            elif r!=0:C.update(dict(zip(r[0].tolist(),r[1].tolist())))
            if n%60==0:print(n,len(ks),round(time.time()-t),flush=True)
    print(C)
