# average photo colour over each building footprint, for roof colours
import json,math,numpy as np,pyarrow.parquet as pq,shapely
A=np.load('data/m16.npy',mmap_mode='r');n=2**16*256;x0,y0=3672*256,28608*256;o={}
t=pq.read_table('data/building.parquet',columns=['id','geometry'])
for i,g in zip(t['id'].to_pylist(),shapely.from_wkb(t['geometry'].to_pylist())):
    b=g.bounds;X=lambda l:(l+180)/360*n-x0;Y=lambda a:(1-math.asinh(math.tan(math.radians(a)))/math.pi)/2*n-y0
    cx,cy=X(g.centroid.x),Y(g.centroid.y);w=max(1,(X(b[2])-X(b[0]))*.22);h=max(1,(Y(b[1])-Y(b[3]))*.22)
    p=np.asarray(A[max(0,int(cy-h)):int(cy+h)+1,max(0,int(cx-w)):int(cx+w)+1]).reshape(-1,3).astype('f4')
    if not len(p):continue
    c=np.median(p,0);m=c.mean()
    if c[1]>max(c[0],c[2])+14 and m<115:continue            # tree cover, not roof
    c=m+(c-m)*1.15;c=c*np.clip(m,82,205)/max(m,1)
    o[i]='#%02x%02x%02x'%tuple(int(v)//12*12+6 for v in np.clip(c,40,232))
json.dump(o,open('data/roofs.json','w'));print(len(o),'of',len(t),len(set(o.values())))
