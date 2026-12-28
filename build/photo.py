# 0.6 m NAIP -> graded photo tiles z18 (near roads, buildings, beaches) and z17 (all land), plus a z16 mosaic for coarser zooms
import numpy as np,rasterio,math,os,sys,glob,json
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.enums import Resampling as RS
from rasterio.warp import transform_bounds
from PIL import Image,ImageFilter
from scipy.ndimage import gaussian_filter,zoom as nz,binary_opening,binary_dilation,distance_transform_edt
from multiprocessing import Pool
from landmask import land_mask
E=20037508.342789244;R18=2*E/2**18/256;X14,Y14=918,7152;NX,NY=26,22
SEA=np.array([20,58,92],'f4')
F=[]
for f in sorted(glob.glob('data/n/*.tif'),key=lambda f:f[-12:],reverse=True):
    with rasterio.open(f) as d:F.append((f,transform_bounds(d.crs,'EPSG:3857',*d.bounds)))
def grade(a):
    """take the haze off, open the mid-tones, add a little contrast and warmth"""
    lo=np.array([10,17,30],'f4');hi=np.array([226,226,222],'f4')
    v=np.clip((a-lo)/(hi-lo),0,1.15);v=v**np.array([.80,.81,.86],'f4');v=v+.05*np.exp(-v/.12)*np.clip(v/.05,0,1);v=v+.10*np.sin((np.clip(v,0,1)-.5)*2*np.pi)*.5
    g=v@np.array([.3,.59,.11],'f4');return np.clip((g[...,None]+(v-g[...,None])*1.12)*248,0,255)
def low(a,k):h,w=a.shape[:2];return a[:h//k*k,:w//k*k].reshape(h//k,k,w//k,k,-1).mean((1,3))
def block(t):
    bx,by=t;hot=HOT[by*16:by*16+16,bx*16:bx*16+16];z=1 if hot.any() else 2;N=4096//z;P=128//z;K=64//z;R=R18*z # overlap so tone joins are seamless
    x0=-E+(X14+bx)*N*R-P*R;y1=E-(Y14+by)*N*R+P*R;S=N+2*P;B=(x0,y1-S*R,x0+S*R,y1);T=from_origin(x0,y1,R,R)
    M=np.load('data/m16.npy',mmap_mode='r');q=32;h=1024+64
    ys=np.clip(np.arange(by*1024-q,by*1024-q+h),0,M.shape[0]-1);xs=np.clip(np.arange(bx*1024-q,bx*1024-q+h),0,M.shape[1]-1)
    ref=M[ys[0]:ys[-1]+1,xs[0]:xs[-1]+1];ref=np.pad(ref,((int((ys==ys[0]).sum())-1,int((ys==ys[-1]).sum())-1),(int((xs==xs[0]).sum())-1,int((xs==xs[-1]).sum())-1),(0,0)),'edge').astype('f4')
    rl=low(ref,16);best=None;out=np.zeros((S,S,3),'u1');bc=np.full(rl.shape[:2],1e9,'f4')
    for f,b in F:
        if b[0]>=B[2] or b[2]<=B[0] or b[1]>=B[3] or b[3]<=B[1]:continue
        with rasterio.open(f) as d,WarpedVRT(d,crs='EPSG:3857',transform=T,width=S,height=S,resampling=RS.cubic if z==1 else RS.average,nodata=0) as v:a=v.read([1,2,3]).transpose(1,2,0)
        al=low(a.astype('f4'),K);full=low((a.max(-1)>0).astype('f4')[...,None],K)[...,0]>.6
        L=al.mean(-1);c=np.where(full,np.maximum(L-150,0)*6*(rl.mean(-1)<135)+np.maximum(50-L,0)*.1+(best is not None)*4,1e8)
        c=gaussian_filter(np.minimum(c,1e6),.8);pick=c<bc
        if not pick.any():continue
        bc=np.minimum(bc,c);best=1
        pk=np.kron(pick,np.ones((K,K),bool))
        out[pk]=a[pk];del a
    ol=low(out.astype('f4'),K)
    # what is still cloud or empty falls back to the older cloud-free photo, tone-matched
    g=grade(out.astype('f4'));gl=low(g,K)
    bad=((ol.mean(-1)>158)&(ol.max(-1)-ol.min(-1)<32)&(rl.mean(-1)<128))
    bad=binary_dilation(binary_opening(bad,iterations=1),iterations=2)|(ol.max(-1)<3)|(bc>1e5)
    if bad.any():
        k=~bad;gain=np.array([1.02,.98,1.0]) if k.sum()<50 else np.clip((gl[k].mean(0)+4)/(rl[k].mean(0)+4),.7,1.5)
        w=gaussian_filter(bad.astype('f4'),1.0);w=np.maximum(w,bad);w=np.asarray(Image.fromarray(w).resize((S,S),Image.BILINEAR))[...,None]
        rf=np.asarray(Image.fromarray(ref.astype('u1')).resize((S,S),Image.BICUBIC),'f4')*gain;g=g*(1-w)+rf*w;del rf
    # fade open sea into the background colour
    dl=DS[by*64:by*64+64,bx*64:bx*64+64];a=np.clip((dl-250)/1500,0,1).astype('f4')
    if a.any():
        a=np.asarray(Image.fromarray(np.pad(DS,2,'edge')[by*64:by*64+68,bx*64:bx*64+68].astype('f4')).resize((68*K,68*K),Image.BILINEAR))[0:S,0:S];a=np.clip((a-250)/1500,0,1)[...,None];g=g*(1-a)+SEA*a
    im=Image.fromarray(g[P-16:-P+16,P-16:-P+16].astype('u1')).filter(ImageFilter.UnsharpMask(1.3 if z==1 else .9,70,2)).crop((16,16,16+N,16+N));del g
    n8=n7=0;ox,oy=(X14+bx)*16,(Y14+by)*16
    for y,x in zip(*np.nonzero(hot)):
        im.crop((x*256,y*256,x*256+256,y*256+256)).save(f'data/h/18_{ox+x}_{oy+y}.webp',quality=Q8,method=4);n8+=1
    i7=im.resize((2048,2048),Image.LANCZOS) if z==1 else im
    for y in range(8):
        for x in range(8):
            if dl[y*8:y*8+8,x*8:x*8+8].min()<180:i7.crop((x*256,y*256,x*256+256,y*256+256)).save(f'data/h/17_{ox//2+x}_{oy//2+y}.webp',quality=Q7,method=4);n7+=1
    O=np.load('data/p16.npy',mmap_mode='r+');O[by*1024:by*1024+1024,bx*1024:bx*1024+1024]=np.asarray(i7.resize((1024,1024),Image.LANCZOS))
    return t,n7,n8,float(bad.mean())
Q7,Q8=56,54
def init():
    global DS,HOT
    DS=np.load('data/dsea.npy');HOT=np.load('data/hot.npy')
if __name__=='__main__':
    L=land_mask();d=distance_transform_edt(~L[::4,::4])*35.4;H=NY*64;W=NX*64;D=np.full((H,W),9999,'f4');D[:min(H,d.shape[0]),:min(W,d.shape[1])]=d[:H,:W];np.save('data/dsea.npy',D)
    bl=[(x,y) for y in range(NY) for x in range(NX) if D[y*64:y*64+64,x*64:x*64+64].min()<1700]
    if len(sys.argv)>1:bl=[tuple(map(int,a.split(','))) for a in sys.argv[1:]]
    else:
        import shutil;shutil.rmtree('data/h',ignore_errors=True)
    os.makedirs('data/h',exist_ok=True)
    if not os.path.exists('data/p16.npy') or len(sys.argv)==1:
        O=np.lib.format.open_memmap('data/p16.npy','w+',np.uint8,(NY*1024,NX*1024,3));O[:]=SEA.astype('u1');O.flush();del O
    s=[0,0]
    with Pool(4,init) as p:
        for i,(t,a,b,c) in enumerate(p.imap_unordered(block,bl)):
            s[0]+=a;s[1]+=b
            if c>.02 or len(bl)<9:print(t,a,b,round(c,3),flush=True)
            if i%40==0:print(i,len(bl),s,flush=True)
    print('tiles z17,z18',s)
