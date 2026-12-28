# groups tiles into ~1 MB chunks named by content hash, so an update only re-downloads what changed
import sqlite3,os,sys,json,hashlib,glob,shutil,gzip,re
O='app/d';shutil.rmtree(O,ignore_errors=True);os.makedirs(O)
from collections import Counter
def mort(z,x,y):
    x<<=20-z;y<<=20-z;return sum(((x>>i&1)<<2*i)|((y>>i&1)<<2*i+1) for i in range(20))
def tiles(k,d):
    for f in glob.glob(d+'/*'):
        z,x,y=map(int,re.findall(r'\d+',os.path.basename(f))[:3]);yield k,z,x,y,f
def pack(T,name,extra):
    # group: kind, zoom band, spatial order
    T.sort(key=lambda t:(t[0],t[1],mort(*t[1:4])));idx={};files=[];st=dict(buf=[],n=0,ent=[],cur=None)
    def flush():
        if not st['n']:return
        b=b''.join(st['buf']);n=hashlib.sha1(b).hexdigest()[:14];open(f'{O}/{n}.bin','wb').write(b);i=len(files);files.append([n,len(b)])
        for k,o,l in st['ent']:idx[k]=[i,o,l]
        st.update(buf=[],n=0,ent=[])
    lim=1_000_000 if name=='index' else 1_600_000
    for k,z,x,y,f in T:
        g=(k,max(z,12) if k!='v' else max(z,13))
        if g!=st['cur'] or st['n']>lim:flush();st['cur']=g
        b=open(f,'rb').read() if isinstance(f,str) else f
        if k in 'vm':b=gzip.compress(b,9,mtime=0)
        st['ent'].append((f'{k}/{z}/{x}/{y}',st['n'],len(b)));st['buf'].append(b);st['n']+=len(b)
    flush();tot=sum(f[1] for f in files)
    json.dump({**extra,'files':files,'tiles':idx,'bytes':tot},open(f'app/{name}.json','w'),separators=(',',':'))
    c=Counter((t[0],t[1]) for t in T);print(name,dict(c),'files',len(files),'MB',round(tot/1e6,1),'index KB',os.path.getsize(f'app/{name}.json')//1024)
CR='© OpenStreetMap contributors, Overture Maps, USGS, USDA, NOAA, USACE, Copernicus Sentinel data'
T=list(tiles('t','data/t'))+list(tiles('s','data/s'));db=sqlite3.connect('data/v.mbtiles')
for z,x,y,b in db.execute('select zoom_level,tile_column,tile_row,tile_data from tiles'):T.append(('v',z,x,2**z-1-y,gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b))
pack(T,'index',{'sz':16,'credit':CR})
pack(list(tiles('t','data/t15'))+list(tiles('s','data/h'))+list(tiles('m','data/m')),'index-hd',{'sz':18})
