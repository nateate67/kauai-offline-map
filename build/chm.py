# height above ground on a 1 m UTM grid, stored as quarter-metres (255 = no scan)
import numpy as np,glob
from scipy.ndimage import distance_transform_edt,gaussian_filter,minimum_filter
from concurrent.futures import ProcessPoolExecutor
W,H=54600,43600
def f(p):
    d=np.load(p);t=d['top'];g=d['g'];ok=t>-90;v=g<900
    if v.sum()<200:return
    i=distance_transform_edt(~v,return_distances=False,return_indices=True);G=g[tuple(i)];G=gaussian_filter(minimum_filter(G,5),2.5)
    h=np.where(ok,np.clip((t-G)*4,0,254),255).astype('u1')
    # single missing cells take a neighbour's value
    m=h==255;j=distance_transform_edt(m,return_indices=True);h=np.where(m&(j[0]<=1.5),h[tuple(j[1])],h)
    O=np.load('data/chm.npy',mmap_mode='r+');a,b=int(d['a']),int(d['b']);s=O[b:b+h.shape[0],a:a+h.shape[1]];s[:]=np.where(s==255,h,np.where(h==255,s,np.maximum(s,h)))
if __name__=='__main__':
    O=np.lib.format.open_memmap('data/chm.npy','w+',np.uint8,(H,W));O[:]=255;O.flush();del O
    with ProcessPoolExecutor(3) as ex:list(ex.map(f,sorted(glob.glob('data/ld/*.npz'))))
    O=np.load('data/chm.npy',mmap_mode='r')[::10,::10];c=O<255;print('km2 covered',c.sum()*1e-4,'canopy>3m',(c&(O>12)).sum()*1e-4)
