# combine sharp USGS aerials with the cloud-free Sentinel mosaic: detail from USGS, overall colour from Sentinel, clouds replaced
import numpy as np,os,glob,re
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import gaussian_filter,binary_opening,binary_dilation
Image.MAX_IMAGE_PIXELS=None
S=Image.open('data/base15.jpg');W,H=S.width*2,S.height*2;x0,y0=3672,28608
U=np.zeros((H,W,3),np.uint8);K=np.zeros((H//256,W//256),bool)
def ld(f):
    x,y=map(int,re.findall(r'\d+',os.path.basename(f)));x-=x0;y-=y0
    U[y*256:y*256+256,x*256:x*256+256]=np.asarray(Image.open(f).convert('RGB'));K[y,x]=1
with ThreadPoolExecutor(4) as ex:list(ex.map(ld,glob.glob('data/u/*.jpg')))
k=16;h,w=H//k,W//k
sm=np.asarray(S.resize((w,h),Image.BOX),'f4');um=np.asarray(Image.fromarray(U).resize((w,h),Image.BOX),'f4')
M=np.repeat(np.repeat(K,16,0),16,1).astype('f4')
s=6
def bl(a,m):return np.stack([gaussian_filter(a[...,i]*m,s)/(gaussian_filter(m,s)+1e-3) for i in range(3)],-1)
blank=(um.max(-1)<6)|(um.min(-1)>250);M[binary_dilation(blank,iterations=2)&(M>0)]=0
from landmask import land_mask
D=land_mask()
land=np.zeros((h,w),bool);q=D[::4,::4];land[:min(h,q.shape[0]),:min(w,q.shape[1])]=q[:h,:w]
from scipy.ndimage import distance_transform_edt
near=np.clip(1-(distance_transform_edt(~land)*35.4-220)/280,0,1)
on=land&(M>0)
wb=np.array([np.median(sm[on][:,i])/np.median(um[on][:,i]) for i in range(3)]);wb=(wb/wb.mean())**.6;wb/=wb.mean();print('white balance',wb.round(2))
ub=um*wb;t=ub.mean(-1);u_=t*np.median(sm.mean(-1)[on])/np.median(t[on]);df=u_-sm.mean(-1)
sat=(ub.max(-1)-ub.min(-1))/(t+1)
c=binary_opening((um[...,1]>165)&(um[...,2]>205)&(um[...,0]>125)&(sm.mean(-1)<128)&land,iterations=2);c=binary_dilation(c,iterations=7);print('cloud share',c[on].mean())
m=M*~c
ls,lu=bl(sm,m),bl(ub,m)
lum=(ls.mean(-1)+12)/(lu.mean(-1)+12);chroma=((ls+12)/(lu+12))/lum[...,None]
gain=np.clip(lum,.5,1.9)[...,None]*chroma**.85*wb
al=np.minimum(gaussian_filter(m,2)*(m>0),near)
def up(a,y,n):
    p=1;a=a[max(0,y//k-p):(y+n)//k+p];im=Image.fromarray(a.astype('f4')).resize((W,a.shape[0]*k),Image.BILINEAR);o=(y//k-max(0,y//k-p))*k
    return np.asarray(im)[o:o+n]
out=np.lib.format.open_memmap('data/m16.npy','w+',np.uint8,(H,W,3))
def st(y):
    n=min(512,H-y);b=S.crop((0,y//2,W//2,(y+n)//2)).resize((W,n),Image.BICUBIC);b=np.asarray(b,'f4');u=U[y:y+n].astype('f4');a=up(al,y,n)
    r=np.empty((n,W,3),np.uint8)
    hi=np.clip((u.min(-1)-150)/60,0,1);G=[up(gain[...,i],y,n) for i in range(3)];gm=(G[0]+G[1]+G[2])/3
    for i in range(3):
        v=(u[...,i]+10)*(G[i]*(1-hi)+gm*hi)-10
        v=np.where(v>205,205+(v-205)*.45,v)
        r[...,i]=np.clip(v*a+b[...,i]*(1-a),0,255)
    out[y:y+n]=r
with ThreadPoolExecutor(4) as ex:list(ex.map(st,range(0,H,512)))
out.flush()
Image.fromarray(np.asarray(out[::24,::24])).save('/tmp/m0.jpg')
def cr(lo,la,s=640):
    import math
    n=2**16*256;x=int((lo+180)/360*n)-x0*256;y=int((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*n)-y0*256;return Image.fromarray(np.asarray(out[y-s//2:y+s//2,x-s//2:x+s//2]))
im=Image.new('RGB',(1280,1280))
for i,p in enumerate([(-159.319,22.0765),(-159.454,21.8765),(-159.6617,22.0717),(-159.50,22.206)]):im.paste(cr(*p),(i%2*640,i//2*640))
im.save('/tmp/m1.jpg')
