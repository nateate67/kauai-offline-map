# which z18 tiles matter: near roads, trails with names, buildings, beaches, viewpoints
import json,math,numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_bounds
import shapely
from shapely.geometry import shape
n=2**18;x0,y0=918*16,7152*16;W,H=26*16,22*16
def pr(a):return np.c_[(a[:,0]+180)/360*n-x0,(1-np.arcsinh(np.tan(np.radians(a[:,1])))/np.pi)/2*n-y0]
g=[]
for l,b in(('road',.30),('building',.25),('ground',.3),('poi',.6)):
    for s in open(f'data/v/{l}.geojsonl'):
        f=json.loads(s);p=f['properties']
        if l=='road' and (p['c']=='track' or p['c']=='foot' and not p.get('n')):continue
        if l=='ground' and p['c'] not in('beach','pier'):continue
        if l=='building' and p['t']!='w':continue
        if l=='poi' and p['k'] not in('Viewpoint','Campsite'):continue
        g.append(shapely.transform(shape(f['geometry']),pr).buffer(b*.45,quad_segs=2))
from rasterio.transform import Affine
m=rasterize([(q,1) for q in g],out_shape=(H,W),transform=Affine.identity(),all_touched=True,dtype='u1')
np.save('data/hot.npy',m);print('z18 tiles',int(m.sum()),'km2',m.sum()*.0201)
