# groups tiles into ~1 MB chunks named by content hash, so an update only re-downloads what changed
import sqlite3,os,sys,json,hashlib,glob,shutil,gzip,re
O='app/d';shutil.rmtree(O,ignore_errors=True);os.makedirs(O)
T=[]
for k,d in(('t','data/t'),('s','data/s')):
    for f in glob.glob(d+'/*'):
        z,x,y=map(int,re.findall(r'\d+',os.path.basename(f))[:3]);T.append((k,z,x,y,f))
db=sqlite3.connect('data/v.mbtiles')
for z,x,y,b in db.execute('select zoom_level,tile_column,tile_row,tile_data from tiles'):
    T.append(('v',z,x,2**z-1-y,gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b))
def mort(z,x,y):
    x<<=20-z;y<<=20-z;return sum(((x>>i&1)<<2*i)|((y>>i&1)<<2*i+1) for i in range(20))
# group: kind, zoom band, spatial order
T.sort(key=lambda t:(t[0],t[1],mort(*t[1:4])))
idx={};files=[];buf=b'';ent=[];cur=None
def flush():
    global buf,ent
    if not buf:return
    n=hashlib.sha1(buf).hexdigest()[:14];open(f'{O}/{n}.bin','wb').write(buf);i=len(files);files.append([n,len(buf)])
    for k,o,l in ent:idx[k]=[i,o,l]
    buf=b'';ent=[]
for k,z,x,y,f in T:
    g=(k,max(z,12) if k!='v' else max(z,13))
    if g!=cur or len(buf)>1_000_000:flush();cur=g
    b=open(f,'rb').read() if isinstance(f,str) else f
    if k=='v':b=gzip.compress(b,9,mtime=0)
    ent.append((f'{k}/{z}/{x}/{y}',len(buf),len(b)));buf+=b
flush()
tot=sum(f[1] for f in files);sz=max(t[1] for t in T if t[0]=='s');CR='© OpenStreetMap contributors, Overture Maps, USGS, Copernicus Sentinel data'+(', USDA NAIP' if sz>15 else '')
json.dump({'sz':sz,'credit':CR,'files':files,'tiles':idx,'bytes':tot},open('app/index.json','w'),separators=(',',':'))
from collections import Counter
c=Counter()
for k,z,x,y,f in T:c[k,z]+=1
print(dict(c));print('files',len(files),'MB',round(tot/1e6,1),'index KB',os.path.getsize('app/index.json')//1024)
