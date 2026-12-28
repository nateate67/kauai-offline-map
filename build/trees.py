# paints the foliage sheet used for the 3D trees: 5 broadleaf crowns, 2 coconut palms, 1 ironwood (512 px cells, transparent)
import numpy as np,math
from PIL import Image,ImageDraw,ImageFilter
C=512;K=2;S=C*K;rng=np.random.default_rng(11);sun=np.array([.45,.35,.82]);sun/=np.linalg.norm(sun)
def cell():im=Image.new('RGBA',(S,S),(70,88,48,0));return im,ImageDraw.Draw(im)
def trunk(d,x0,y0,x1,y1,w0,w1,col):
    n=40
    for i in range(n):
        t=i/n;x=x0+(x1-x0)*t+math.sin(t*3)*S*.008;y=y0+(y1-y0)*t;w=w0+(w1-w0)*t
        for j in np.linspace(-1,1,9):
            v=.55+.45*(1-(j-.35)**2)*rng.uniform(.8,1.1);d.ellipse([x+j*w-w*.22,y-S/n*.6,x+j*w+w*.22,y+S/n*.6],fill=tuple(int(c*v) for c in col)+(255,))
def broad(seed,wide):
    r=np.random.default_rng(seed);im,d=cell();trunk(d,S*.5,S*.99,S*.5,S*.55,S*.022,S*.014,(112,92,72))
    for a in(-1,-.5,.45,.95):trunk(d,S*.5,S*(.80-.03*abs(a)),S*(.5+a*.22*wide),S*.55,S*.012,S*.006,(105,86,68))
    # crown = several overlapping leaf masses
    B=[(0,0,.62,.30)]+[(r.uniform(-.33,.33)*wide,r.uniform(-.2,.2),r.uniform(.44,.84),r.uniform(.07,.16)) for _ in range(26)]
    P=[]
    for x,y,z,q in B:
        n=int(5200*(q/.2)**2);v=r.normal(size=(n,3));v/=np.linalg.norm(v,axis=1)[:,None];v*=(r.uniform(.72,1.05,n))[:,None];P.append(np.c_[x+v[:,0]*q*1.12*wide,y+v[:,1]*q,z+v[:,2]*q*.78,v@sun])
    P=np.vstack(P);P=P[(P[:,2]>.36)&(P[:,2]<.985)&(abs(P[:,0])<.485)];P=P[np.argsort(-P[:,1])]
    lo,hi=P[:,2].min(),P[:,2].max()
    for x,y,z,l in P:
        a=(z-lo)/(hi-lo);v=(.30+.34*max(l,-.3)+.42*a+.10*(-y))*r.uniform(.72,1.25);h=r.uniform(-1,1);c=np.array([104+20*h,140+8*h,58-10*h])*np.clip(v,.12,1.35)
        s=S*r.uniform(.0035,.0085);t=r.uniform(.5,1.6);px,py=S*(.5+x),S*(1-z);d.ellipse([px-s*t,py-s,px+s*t,py+s],fill=tuple(int(min(255,q)) for q in c)+(255,))
    return im
def palm(seed):
    r=np.random.default_rng(seed);im,d=cell();lean=r.uniform(-.05,.05);tx,ty=.5+lean,.30;trunk(d,S*.5,S*.99,S*tx,S*ty,S*.013,S*.0085,(150,134,112))
    F=[]
    for i in range(24):
        a=2*math.pi*i/24+r.uniform(-.12,.12);F.append((math.sin(a),a,r.uniform(.36,.47),r.uniform(.03,.24)))
    for dep,a,L,up in sorted(F,reverse=True):
        ca=math.cos(a);prev=None
        for t in np.linspace(0,1,46):
            x=tx+ca*L*t*(1-.12*t);y=ty-up*math.sin(t*2.2)*1.05+(.22-up*.3)*t**2.3+dep*.05*t
            v=(.62+.38*(1-dep)/2)*(1.08-.35*t)*r.uniform(.8,1.15);col=np.array([122,146,62])*v
            if prev:
                d.line([S*prev[0],S*prev[1],S*x,S*y],fill=(int(150*v),int(150*v),int(80*v),255),width=max(2,int(S*.004*(1-t))))
                ln=.075*math.sin(math.pi*min(1,t*.92+.08))**.7
                for sd in(-1,1):
                    q=r.uniform(.8,1.15);ex=x+ca*.028+sd*ln*.35*abs(math.sin(a))*q;ey=y+ln*(.75+.25*sd*0)*q*(1 if sd>0 else .45)
                    d.line([S*x,S*y,S*ex,S*ey],fill=tuple(int(min(255,c*(1.0 if sd>0 else 1.18))) for c in col)+(255,),width=max(2,int(S*.0042)))
            prev=(x,y)
    for _ in range(7):x,y=S*(tx+r.uniform(-.016,.016)),S*(ty+r.uniform(.0,.025));d.ellipse([x-9,y-9,x+9,y+9],fill=(116,98,50,255))
    return im
def iron(seed):
    r=np.random.default_rng(seed);im,d=cell();trunk(d,S*.5,S*.99,S*.5,S*.06,S*.014,S*.003,(100,84,68))
    P=[]
    for _ in range(26000):
        z=r.uniform(.14,.98);w=.23*(1-z)**.55*(1+.16*math.sin(z*31+r.uniform(-1.4,1.4)))*r.uniform(.8,1.12)+.012;a=r.uniform(0,2*math.pi);q=math.sqrt(r.uniform(.1,1));P.append((math.sin(a)*q,math.cos(a)*q*w,z,math.cos(a)*q))
    for dep,x,z,l in sorted(P,reverse=True):
        v=(.42+.25*l+.28*z-.15*dep)*r.uniform(.7,1.25);x0,y0=S*(.5+x),S*(1-z);L=S*.014
        d.line([x0,y0,x0+x*L*3+r.uniform(-3,3),y0+L*r.uniform(.4,1.2)],fill=(int(96*v),int(120*v),int(70*v),255),width=3)
    return im
A=Image.new('RGBA',(C*4,C*2),(70,88,48,0))
for i,c in enumerate([broad(1,1),broad(2,1.08),broad(3,.92),broad(4,1.1),palm(5),palm(8),iron(7),broad(9,1.0)]):
    c=c.resize((C,C),Image.LANCZOS);A.paste(c,(i%4*C,i//4*C))
# spread colour under the transparent edge so distant trees get no halo
a=np.asarray(A).astype('f4');al=a[...,3:]/255;num=a[...,:3]*al;den=al.copy()
from scipy.ndimage import gaussian_filter
b=np.stack([gaussian_filter(num[...,i],6) for i in range(3)],-1)/(gaussian_filter(den[...,0],6)[...,None]+1e-3);w=np.clip(al*1.0,0,1);rgb=a[...,:3]*w+np.where(gaussian_filter(den[...,0],6)[...,None]>.01,b,(70,88,48))*(1-w)
Image.fromarray(np.dstack([np.clip(rgb,0,255),a[...,3]]).astype('u1')).save('app/trees.webp',quality=82,method=5,exact=True)
import os;print(os.path.getsize('app/trees.webp')//1024,'KB');bg=Image.new('RGBA',A.size,(150,170,150,255));bg.alpha_composite(Image.open('app/trees.webp').convert('RGBA'));bg.convert('RGB').resize((1400,700)).save('/tmp/tr.jpg')
