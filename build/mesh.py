# 3D buildings (sloped roofs, real heights where scanned) and tree positions, packed per z16 tile.
# verts: int16 x,y (8192/tile), z (0.1 m, absolute), h (0.1 m above ground), u (0.1 m along wall), colour RGB565 (0 = use the photo)
# trees: int16 x,y,z(0.1 m), uint8 height (0.25 m), uint8 crown radius (0.1 m)
import numpy as np,json,math,shapely,pyarrow.parquet as pq,hashlib,os,shutil,sys
from collections import defaultdict
from pyproj import Transformer
from shapely.geometry import Polygon
from rasterio.features import shapes,rasterize
from rasterio.transform import Affine
from scipy.ndimage import maximum_filter,uniform_filter,gaussian_filter,label
import mapbox_earcut as ec
n16=2**16;X0,Y0=918*4,7152*4;U0,V1=417000,2460200
T=Transformer.from_crs(26904,4326,always_xy=True);I=Transformer.from_crs(4326,26904,always_xy=True)
CH=np.load('data/chm.npy',mmap_mode='r');DM=np.load('data/dem15.npy',mmap_mode='r');P16=np.load('data/p16.npy',mmap_mode='r')
def merc(lo,la):return (np.asarray(lo)+180)/360*n16-X0,(1-np.arcsinh(np.tan(np.radians(la)))/np.pi)/2*n16-Y0   # z16 tile units
def elev(tx,ty):
    x=np.clip(tx*128-.5,0,DM.shape[1]-1.01);y=np.clip(ty*128-.5,0,DM.shape[0]-1.01);i=x.astype(int);j=y.astype(int);a=x-i;b=y-j
    v=lambda j,i:np.maximum(DM[j,i],0)
    return (v(j,i)*(1-a)+v(j,i+1)*a)*(1-b)+(v(j+1,i)*(1-a)+v(j+1,i+1)*a)*b
B=defaultdict(list);TR=defaultdict(list)
def tri(p,holes=()):
    r=[np.asarray(p.exterior.coords)[:-1]]+[np.asarray(h.coords)[:-1] for h in p.interiors];v=np.vstack(r)
    return v,ec.triangulate_float64(v,np.cumsum([len(a) for a in r]).astype(np.uint32))
def polys(g):return [q for q in ([g] if g.geom_type=='Polygon' else getattr(g,'geoms',[])) if q.geom_type=='Polygon' and q.area>1]
def c565(r,g,b):return max(1,(int(r)>>3)<<11|(int(g)>>2)<<5|int(b)>>3)
WALL=[(238,232,220),(228,220,204),(214,222,220),(240,236,228),(214,202,184),(226,210,190),(200,208,204),(232,228,214)]
real=est=0;foot=[]
d=pq.read_table('data/building.parquet',columns=['id','geometry','height','num_floors','class','subtype','is_underground']).to_pylist()
for r in d:
    if r['is_underground']:continue
    G=shapely.transform(shapely.from_wkb(r['geometry']),lambda a:np.c_[I.transform(a[:,0],a[:,1])])
    for g in polys(G):
        g=g.simplify(.25)
        if g.geom_type!='Polygon' or g.area<9:continue
        foot.append(g);hs=int(hashlib.md5(r['id'].encode()).hexdigest()[:6],16)
        a,b,c,e=g.bounds;x0,y0=int(a-U0)-1,int(V1-e)-1;w,h=int(c-a)+4,int(e-b)+4;win=None
        if 0<=x0 and 0<=y0 and x0+w<CH.shape[1] and y0+h<CH.shape[0]:
            win=np.asarray(CH[y0:y0+h,x0:x0+w]);tf=Affine(1,0,U0+x0,0,-1,V1-y0);m=rasterize([g.buffer(-.4) if g.buffer(-.4).area>4 else g],out_shape=win.shape,transform=tf,dtype='u1')>0;v=win[m]
        A=g.area;scan=win is not None and len(v)>5 and (v<255).mean()>.7
        if scan:
            v=v[v<255]/4;med=np.median(v);scan=med>2.1
        if scan:eave,ridge=float(np.percentile(v,22)),float(np.percentile(v,93));eave=max(eave,2.2);real+=1
        else:
            H=r['height'] or (r['num_floors'] or 0)*3.2 or (2.8 if A<35 else 4.8 if A<450 else 6.5 if A<1500 else 8)
            if r['class'] in('hotel','apartments') and not r['height']:H=max(H,9)
            H=min(H,45);ridge=H;eave=H*.66 if A<700 and H<10 else H-.3;est+=1
        rad=math.sqrt(A/math.pi)
        try:rad=shapely.maximum_inscribed_circle(g,tolerance=.4).length
        except Exception:pass
        if ridge-eave>rad*1.1:eave=ridge-rad*1.1       # nothing steeper than ~48 degrees
        flat=ridge-eave<.8 or (A>900 and not scan)
        V=[]   # lists of (utm xy, height above ground, u, colour)
        def wall(ring,lo,hi,col):
            q=np.asarray(ring.coords);u=0
            for p1,p2 in zip(q,q[1:]):
                L=math.dist(p1,p2);V.extend([(p1,lo,u,col),(p2,lo,u+L,col),(p2,hi,u+L,col),(p1,lo,u,col),(p2,hi,u+L,col),(p1,hi,u,col)]);u+=L
        def cap(p,z):
            v,i=tri(p);z=z if callable(z) else (lambda k,z=z:z)
            for k in i:V.append((v[k],z(k),0,0))
        col=c565(*WALL[hs%8])
        if scan and A>420 and ridge-eave>4.6:   # stepped or towered building: follow the scan
            s=np.where(win==255,0,win/4.);s=np.where(m,s,0);base=max(2.5,float(np.percentile(v,8)));wall(g.exterior,-3,base,col);cap(g,base)
            z=base
            while z+1.3<ridge+.6:
                z2=z+1.6;k=(gaussian_filter(s,.7)>z+.8)
                if k.sum()<14:break
                for q,_ in shapes(k.astype('u1'),mask=k,transform=tf):
                    q=shapely.make_valid(shapely.geometry.shape(q).simplify(1.1)).intersection(g)
                    for q in polys(q):
                        if q.area>14:wall(q.exterior,z,z2,col);cap(q,z2)
                z=z2
        elif flat:
            H=(eave+ridge)/2 if scan else ridge;wall(g.exterior,-3,H,col);[wall(q,-3,H,col) for q in g.interiors];cap(g,H)
        else:
            wall(g.exterior,-3,eave,col);ov=g.buffer(.45,join_style='mitre');ov=ov if ov.geom_type=='Polygon' else g;ov=Polygon(ov.exterior);z0=eave-.15
            outer=ov
            for fr in(.5,.93):
                inn=[q for q in polys(ov.buffer(-(rad+.45)*fr,join_style='mitre'))];z1=eave+(ridge-eave)*min(1,fr*1.03)
                if not inn or outer.geom_type!='Polygon':break
                inn=[Polygon(q.exterior) for q in inn if outer.contains(q)]
                if len(inn)!=1:break
                q=inn[0];hp=Polygon(outer.exterior,[q.exterior]);k0=len(outer.exterior.coords)-1
                cap(hp,lambda k,k0=k0,z0=z0,z1=z1:z0 if k<k0 else z1);outer=q;z0=z1
            if outer is ov:c_=outer.representative_point() if not outer.contains(outer.centroid) else outer.centroid;q=np.asarray(outer.exterior.coords);[V.extend([(p1,z0,0,0),(p2,z0,0,0),((c_.x,c_.y),ridge,0,0)]) for p1,p2 in zip(q,q[1:])]
            else:cap(outer,z0)
        xy=np.array([p[0] for p in V]);lo,la=T.transform(xy[:,0],xy[:,1]);tx,ty=merc(lo,la)
        rg=np.asarray(g.exterior.coords);lo,la=T.transform(rg[:,0],rg[:,1]);bz=float(np.percentile(elev(*merc(lo,la)),35))
        cx,cy=int(tx.mean()),int(ty.mean());h=np.array([p[1] for p in V])
        q=np.empty((len(V),6),'i4');q[:,0]=np.round((tx-cx)*8192);q[:,1]=np.round((ty-cy)*8192);q[:,2]=np.round((bz+h)*10);q[:,3]=np.round(h*10);q[:,4]=np.round(np.array([p[2] for p in V])*10)%30000;q[:,5]=[p[3] for p in V]
        B[cx,cy].append(q)
print('buildings scanned',real,'estimated',est,'verts',sum(len(a) for v in B.values() for a in v),flush=True)
# ---- trees
rd=[]
for s in open('data/v/road.geojsonl'):
    f=json.loads(s);k={'major':5,'mid':4.5,'minor':3.5,'service':2.5,'track':1.5,'foot':.8}[f['properties']['c']];rd.append((shapely.transform(shapely.geometry.shape(f['geometry']),lambda a:np.c_[I.transform(a[:,0],a[:,1])]),k))
W,H=CH.shape[1],CH.shape[0];tf=Affine(1,0,U0,0,-1,V1)
keep=rasterize([(g.buffer(k),1) for g,k in rd]+[(g.buffer(.8),1) for g in foot],out_shape=(H,W),transform=tf,dtype='u1')
near=rasterize([(g.buffer(130),1) for g,k in rd]+[(g.buffer(130),1) for g in foot],out_shape=(H//4,W//4),transform=Affine(4,0,U0,0,-4,V1),dtype='u1')
rng=np.random.default_rng(3);tot=[0,0]
def put(px,py,h,rad,kind,palm=None):
    lo,la=T.transform(U0+px+.5,V1-py-.5);tx,ty=merc(lo,la);z=elev(tx,ty);ok=(tx>0)&(ty>0)&(tx<104)&(ty<88)&(z>.3)
    if palm is not None:pl=(palm&(z<45))[ok]
    else:pl=None
    tx,ty,z,h,rad=[a[ok] for a in(tx,ty,z,h,rad)];tot[kind]+=len(tx);i,j=tx.astype(int),ty.astype(int);k=j*1000+i;o=np.argsort(k,kind='stable')
    q=np.zeros(len(tx),dtype=[('x','<i2'),('y','<i2'),('z','<i2'),('h','u1'),('r','u1')]);q['x']=(tx-i)*8192;q['y']=(ty-j)*8192;q['z']=z*10;q['h']=np.clip(h*4,8,250);q['r']=np.clip(rad*10,10,90).astype(int)//2*2+(0 if pl is None else pl)
    q=q[o];k=k[o];s=np.r_[0,np.nonzero(np.diff(k))[0]+1,len(k)]
    for a,b in zip(s,s[1:]):
        if b>a:TR[int(k[a]%1000),int(k[a]//1000)].append(q[a:b])
S=2000
for y in range(0,H,S):
    for x in range(0,W,S):
        nr=near[y//4:(y+S)//4,x//4:(x+S)//4]
        if not nr.any():continue
        c=np.asarray(CH[y:y+S,x:x+S]);kp=keep[y:y+S,x:x+S]>0;hh,ww=c.shape
        N=np.zeros((hh,ww),bool);b=np.kron(nr,np.ones((4,4),bool));N[:b.shape[0],:b.shape[1]]=b[:hh,:ww]
        sc=c<255;f=np.where(sc&~kp,c/4.,0);f=np.where(f>38,0,f);g=gaussian_filter(f,1.1)
        pk=(g==maximum_filter(g,7))&(g>2.4)&N;py,px=np.nonzero(pk)
        if len(px):
            h=np.maximum(f[py,px],g[py,px]*1.1);fill=uniform_filter((f>2.5).astype('f4'),11)[py,px]
            palm=(h>6)&(h<27)&((fill<.40)|(fill<.62)&(rng.random(len(h))<.35));put(x+px,y+py,h,np.where(palm,np.clip(1.6+h*.09,2.2,3.4),np.minimum(np.clip(1.5+h*.27,1.9,7.5),h*.68)),0,palm)
        # outside the scan: dense dark-green canopy in the photo
        if (~sc&N).sum()>50:
            gy,gx=np.mgrid[4:hh:8,4:ww:8];gx=(gx+rng.uniform(-3.4,3.4,gx.shape)).ravel().astype(int).clip(0,ww-1);gy=(gy+rng.uniform(-3.4,3.4,gy.shape)).ravel().astype(int).clip(0,hh-1)
            o=~sc[gy,gx]&N[gy,gx]&~kp[gy,gx];gx,gy=gx[o],gy[o]
            if len(gx):
                lo,la=T.transform(U0+x+gx+.5,V1-y-gy-.5);tx,ty=merc(lo,la);i=(tx*256).astype(int);j=(ty*256).astype(int);o=(i>1)&(j>1)&(i<P16.shape[1]-2)&(j<P16.shape[0]-2);i,j,gx,gy=i[o],j[o],gx[o],gy[o]
                if len(i):
                    a,b_=j.min(),i.min();q=np.asarray(P16[a:j.max()+1,b_:i.max()+1]).astype('f4');cl=q[j-a,i-b_];L=cl.mean(-1);o=(cl[:,1]>cl[:,2]+6)&(cl[:,1]>cl[:,0]+3)&(L<92)&(L>16)
                    gx,gy=gx[o],gy[o];h=rng.uniform(4.5,10,len(gx));put(x+gx,y+gy,h,2.1+h*.3,1)
print('trees scanned',tot[0],'estimated',tot[1],'max per tile',max(sum(len(a) for a in v) for v in TR.values()))
shutil.rmtree('data/m',ignore_errors=True);os.makedirs('data/m');s=0
for k in set(B)|set(TR):
    b=np.vstack(B[k]) if k in B else np.zeros((0,6),'i4');t=np.concatenate(TR[k]) if k in TR else np.zeros(0,'V8')
    if len(t)>1:t=t[rng.permutation(len(t))]     # shuffled so a prefix is an even thinning for far tiles
    q=b.astype(np.uint16).astype('<u2').tobytes() if len(b) else b''
    f=f'data/m/16_{X0+k[0]}_{Y0+k[1]}.bin';open(f,'wb').write(np.array([len(b),len(t)],'<u4').tobytes()+q+t.tobytes());s+=os.path.getsize(f)
print('mesh tiles',len(set(B)|set(TR)),'MB raw',s/1e6)
