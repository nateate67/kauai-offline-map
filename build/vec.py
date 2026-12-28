import unicodedata,pyarrow.parquet as pq,json,shapely,numpy as np,hashlib,re,os,subprocess,sys,math
from shapely.ops import transform
from shapely.strtree import STRtree
from collections import Counter,defaultdict
LA=22.05;KX=111320*math.cos(math.radians(LA));KY=110700
m=lambda g:shapely.transform(g,lambda a:a*[KX,KY]); w=lambda g:shapely.transform(g,lambda a:a/[KX,KY])
BB=(-159.82,21.84,-159.26,22.26)
def rd(t):
    for r in pq.read_table(f'data/{t}.parquet').to_pylist():
        r['g']=shapely.from_wkb(r['geometry']);r['n']=unicodedata.normalize('NFC',((r.get('names') or {}).get('primary') or '').strip()).replace('`','ʻ');yield r
out=defaultdict(list)
def add(l,_g,mn,mx=None,**p):
    if _g.is_empty:return
    out[l].append({'type':'Feature','tippecanoe':{'minzoom':mn,**({'maxzoom':mx} if mx else {})},'properties':{k:v for k,v in p.items() if v not in (None,'')},'geometry':json.loads(shapely.to_geojson(shapely.set_precision(_g,1e-7,mode='pointwise')))})
S=[] # search index: [name,kind,lon,lat,extra]
def idx(n,k,_g,**e):
    p=_g if _g.geom_type=='Point' else _g.representative_point();S.append([n,k,round(p.x,5),round(p.y,5),e])
# --- land, water
trees=[];woods=[]
for r in rd('land'):
    c,g,n=r['class'],r['g'],r['n']
    if c=='tree' and g.geom_type=='Point':trees.append(g)
    elif c=='tree_row' and g.geom_type=='LineString':
        L=m(g);trees+=[w(L.interpolate(d)) for d in np.arange(0,L.length,9)]
    elif c in('beach','sand','dune') and g.area:
        add('ground',g,10,c='beach');
        if n:add('nature',g.representative_point(),11,n=n,c='beach');idx(n,'Beach',g)
    elif c in('wood','forest') and g.area:woods.append(g)
    elif c in('peak','hill','ridge','cave_entrance','volcanic_caldera_rim','saddle','cliff') and n:
        add('nature',g.representative_point(),10 if c=='peak' else 12,n=n,c='peak' if c in('peak','hill') else 'land',e=r['elevation']);idx(n,{'peak':'Peak','hill':'Hill'}.get(c,'Landform'),g)
for r in rd('water'):
    c,g,n=r['class'],r['g'],r['n']
    if r['subtype']=='ocean':continue
    if g.geom_type in('Polygon','MultiPolygon'):add('ground',g,11,c='pool' if c=='swimming_pool' else 'water')
    elif g.geom_type in('LineString','MultiLineString'):add('stream',g,11 if c=='river' else 13,n=n,c=c)
    if n and c in('waterfall','bay','cape','spring','reservoir','lagoon'):
        add('nature',g.representative_point(),11 if c in('waterfall','bay') else 13,n=n,c='fall' if c=='waterfall' else 'water');idx(n,{'waterfall':'Waterfall','bay':'Bay','cape':'Point'}.get(c,'Water'),g)
for r in rd('land_use'):
    c,g,n=r['class'],r['g'],r['n']
    if not g.area:continue
    k={'fairway':'fair','green':'green','tee':'green','bunker':'beach','pitch':'pitch','water_hazard':'water','lateral_water_hazard':'water','cemetery':None}.get(c)
    if k:add('ground',g,13,c=k)
    if n and c=='hospital':add('poi',g.representative_point(),12,n=n,k='Hospital',g='health',r=0);idx(n,'Hospital',g,g='health')
    if n and c in('park','state_park','nature_reserve','wilderness_area','golf_course'):add('nature',g.representative_point(),11,n=n,c='park');idx(n,'Golf' if c=='golf_course' else 'Park',g)
# --- roads + routing graph
SP={'motorway':90,'trunk':80,'primary':70,'secondary':56,'tertiary':48,'unclassified':40,'residential':34,'living_street':22,'service':18,'unknown':22,'track':14}
node={};edges=[];roadn=defaultdict(list);nodes=[];seglines=[]
def nid(p):
    k=(round(p[0],6),round(p[1],6))
    if k not in node:node[k]=len(nodes);nodes.append(k)
    return node[k]
for r in rd('segment'):
    if r['subtype']!='road':continue
    c,g,n=r['class'],r['g'],r['n']
    L=m(g);seglines.append(L)
    surf=((r['road_surface'] or [{}])[0] or {}).get('value')
    fl={v for f in (r['road_flags'] or []) for v in (f.get('values') or [])}
    refs=[x.get('ref') for x in (r['routes'] or []) if x.get('ref')]
    foot=c in('footway','path','steps','cycleway','pedestrian','bridleway')
    mn=8 if c in('primary','trunk') else 10 if c=='secondary' else 11 if c=='tertiary' else 14 if c in('service','footway','steps') else 12
    if foot and L.length>600:mn=12
    add('road',g,mn,n=n,c='foot' if foot else 'major' if c in('primary','trunk','motorway') else 'mid' if c in('secondary','tertiary') else 'track' if c=='track' or surf in('unpaved','gravel','dirt') and c!='service' else 'service' if c in('service',) else 'minor',ref=refs[0] if refs else None,br=1 if 'is_bridge' in fl else None)
    if n:roadn[n].append((L.length,g,foot))
    # routing: split at connectors; access denials and one-ways
    fwd=bwd=True;walk=foot
    for a in (r['access_restrictions'] or []):
        wh=a.get('when') or {};hd=wh.get('heading');md=wh.get('mode')
        if wh.get('during') or wh.get('using') or wh.get('recognized') or wh.get('vehicle'):continue
        if a['access_type']=='denied' and not a.get('between') and (not md or set(md)&{'motor_vehicle','car','vehicle'}):
            if hd=='forward':fwd=False
            elif hd=='backward':bwd=False
            else:fwd=bwd=False
    co=list(g.coords);cum=[0]
    ml=list(L.coords)
    for a,b in zip(ml,ml[1:]):cum.append(cum[-1]+math.dist(a,b))
    cs=sorted({0.0,1.0}|{x['at'] for x in r['connectors']})
    sp=SP.get(c,18)*(0.6 if surf in('unpaved','gravel','dirt') and c!='track' else 1)
    for a,b in zip(cs,cs[1:]):
        da,db=a*cum[-1],b*cum[-1]
        if db-da<.05:continue
        pt=lambda d:L.interpolate(d).coords[0]
        P=[pt(da)]+[p for p,q in zip(ml,cum) if da+.01<q<db-.01]+[pt(db)]
        P=[(x/KX,y/KY) for x,y in P]
        edges.append([P,db-da,0 if foot else sp,(1 if fwd else 0)|(2 if bwd else 0),n or (refs[0] if refs else '')])
# connector endpoints from adjacent segments agree to ~1 m: snap by rounding to a merged grid
from scipy.spatial import cKDTree
E=np.array([[p[0]*KX,p[1]*KY] for e in edges for p in(e[0][0],e[0][-1])]);T=cKDTree(E);par=list(range(len(E)))
def f(i):
    while par[i]!=i:par[i]=par[par[i]];i=par[i]
    return i
for i,j in T.query_pairs(.6):par[f(i)]=f(j)
ids={};N=[]
def gi(i):
    r=f(i)
    if r not in ids:ids[r]=len(N);N.append(E[r])
    return ids[r]
names=[''];ni={'':0};G=[]
for k,(P,d,sp,ow,n) in enumerate(edges):
    if n not in ni:ni[n]=len(names);names.append(n)
    c=[(round((x+160)*1e5),round((y-21)*1e5)) for x,y in P];fl=[c[0][0],c[0][1]]
    for a,b in zip(c,c[1:]):fl+=[b[0]-a[0],b[1]-a[1]]
    G.append([gi(2*k),gi(2*k+1),round(d,1),round(sp),ow,ni[n],fl])
json.dump({'n':len(N),'names':names,'e':G},open('app/routes.json','w'),separators=(',',':'),ensure_ascii=False)
print('graph',len(N),len(G),'oneway',sum(e[4] in(1,2) for e in G),'closed',sum(e[4]==0 for e in G))
for n,l in roadn.items():
    l.sort(key=lambda x:-x[0]);idx(n,'Trail' if l[0][2] else 'Road',l[0][1])
# --- buildings: walls + stepped low-poly hip roofs
ROOF=['#8b8f8c','#6f7f73','#7a5a48','#9a6a50','#5f6d78','#a8a294','#54695c','#86503f']
WALL=['#efe8da','#e6ddcc','#dfe5e2','#f1ece4','#d9cfbd','#e4d4c0']
bl=[];import collections
def poly(g):return [g] if g.geom_type=='Polygon' else [p for p in getattr(g,'geoms',[]) if p.geom_type=='Polygon']
smp=None
if os.path.exists('data/roofs.json'):smp=json.load(open('data/roofs.json'))
known=0
for r in rd('building'):
    if r['is_underground']:continue
    for q,g in enumerate(poly(r['g'])):
        M=m(g)
        if M.area<8:continue
        a=M.area;h=int(hashlib.md5(r['id'].encode()).hexdigest()[:6],16);c=r['class'] or '';st=r['subtype'] or ''
        H=r['height'] or (r['num_floors'] or 0)*3.3
        known+=bool(H)
        if not H:H=2.8 if a<35 else 4.6 if a<140 else 5.4 if a<450 else 7 if a<1500 else 8.5
        if c in('hotel','apartments') and not (r['height'] or r['num_floors']):H=max(H,10)
        H=min(H,45);big=a>900 or H>13 or st in('industrial',) or c in('hangar','warehouse')
        rf=(smp or {}).get(r['id']) or ROOF[h%8];wl=WALL[h//8%6]
        add('building',g,13,h=round(H if big else H*.68,1),b=0,k=wl,t='w')
        bl.append(M);nm=r['n']
        if nm:idx(nm,'Building',g)
        if big:
            i=M.buffer(-.7,join_style='mitre')
            for p in poly(i):add('building',w(p),14,h=round(H+.5,1),b=round(H,1),k=rf,t='r')
        else:
            s=M.simplify(.4);mr=s.minimum_rotated_rectangle.exterior.coords
            wd=min(math.dist(mr[0],mr[1]),math.dist(mr[1],mr[2]))
            k=4;lo=H*.68;ov=s.buffer(.45,join_style='mitre')
            for j in range(k):
                i=ov.buffer(-(wd/2+.45)*j/k*.95,join_style='mitre') if j else ov
                for p in poly(i):
                    if p.area>.5:add('building',w(p),14 if j<1 else 15,h=round(lo+(H-lo)*(j+1)/k,2),b=round(lo+(H-lo)*j/k,2),k=rf,t='r')
print('buildings',len(bl),'known height',known)
# --- infrastructure
for r in rd('infrastructure'):
    c,g,n=r['class'],r['g'],r['n']
    if c in('runway','taxiway','apron','taxilane','parking','pier') and g.area:add('ground',g,11 if c=='runway' else 13,c='pier' if c=='pier' else 'park' if c=='parking' else 'air')
    elif c in('runway',):add('ground',w(m(g).buffer(22)),11,c='air')
    elif c in('pier',):add('ground',w(m(g).buffer(1.5)),13,c='pier')
    if n and ('airport' in c or c in('pier','heliport')):p_='Airport' if 'port' in c else 'Pier';add('poi',g.representative_point(),11,n=n,k=p_,g='svc' if 'port' in c else 'out',r=0);idx(n,p_,g)
    if c in('viewpoint','camp_site','toilets','drinking_water','parking','bus_stop') and (n or c in('viewpoint','toilets','drinking_water')):
        lab={'viewpoint':'Viewpoint','camp_site':'Campsite','toilets':'Restroom','drinking_water':'Drinking water','parking':'Parking','bus_stop':'Bus stop'}[c]
        p=g.representative_point();add('poi',p,12 if c in('viewpoint','camp_site') else 15,n=n or lab,k=lab,g='out',r=1);idx(n or lab,lab,g)
# --- places
GR=[('svc','worship|fitness|gym|religious|salon|spa$|doctor|dentist|sport_or|sport_league|sport_court|sport_field|physician|diagnostic'),('food','restaurant|food|cafe|coffee|bar$|bakery|ice_cream|brewery|pizza|deli|juice|eatery|diner|dessert|donut'),('shop','grocery|supermarket|market|store|shop|mall|farmers'),('fuel','gas_station|fuel'),('stay','hotel|resort|lodg|inn$|hostel|vacation_rental|campground|bed_and'),('health','clinic|pharmacy|urgent|emergency|fire_station|police'),('out','beach|park|trail|garden|lookout|waterfall|landmark|museum|histor|attraction|tour|surf|snorkel|dive|golf|boat|marina|zoo|farm|scenic|nature|recreation|sports'),('svc','airport|car_rental|bank|atm|post_office|library|church|laundr|school|visitor')]
# crowd-sourced sights are often pinned at the wrong end of the island, so sights come from OpenStreetMap only
DROP=re.compile('beach|park|historic_site|recreational_trail.*|sports_and_recreation|skate_park|waterfall|monument|national_park|nature_reserve|golf_course|cemetery|playground|dog_park|lighthouse|swimming_pool|animal_attraction|airport|hospital|garden|landmark.*|parking.*|campground|scenic.*|lake|mountain|island|river')
KEEP=re.compile("^Queen.s Bath$|Maluhia Tree Tunnel|Allerton|McBryde|Limahuli|Na .ina Kai")
az=lambda s:re.sub('[^a-z]','',unicodedata.normalize('NFD',s).lower())
TOWN={}
for r in rd('division'):
    if r['subtype']=='locality':TOWN[az(r['n'])]=r['g']
print('towns',sorted(TOWN))
cn=Counter();seen=set();skip=re.compile('real_estate|contractor|consult|lawyer|legal|insurance|software|marketing|financial|construction|property_man|home_service|b2b|manufactur|event_plan|cleaning|photograph')
for r in rd('place'):
    if not r['n'] or r['operating_status']=='permanently_closed' or (r['confidence'] or 0)<.55:continue
    c=r['basic_category'] or ((r['taxonomy'] or {}).get('primary')) or '';hi=' '.join([c]+((r['taxonomy'] or {}).get('hierarchy') or []))
    if skip.search(hi):continue
    gr=next((a for a,p in GR if re.search(p,c)),None) or next((a for a,p in GR if re.search(p,hi)),None)
    if not gr:continue
    if DROP.fullmatch(c) and not KEEP.search(r['n']):cn['dropped sight']+=1;continue
    lc=((r['addresses'] or [{}])[0] or {}).get('locality') or '';t=TOWN.get(az(lc))
    if t and m(r['g']).distance(m(t))>8000:cn['dropped far from its address']+=1;continue
    key=(r['n'].lower(),round(r['g'].x,3),round(r['g'].y,3))
    if key in seen:continue
    seen.add(key);cn[gr]+=1
    ad=(r['addresses'] or [{}])[0] or {};ad=', '.join(x for x in(ad.get('freeform'),ad.get('locality')) if x);ph=(r['phones'] or [''])[0]
    lab=c.replace('_',' ').capitalize();cf=r['confidence']
    add('poi',r['g'],13 if gr in('fuel','health') or cf>.97 and gr=='out' else 14 if cf>.9 else 15,n=r['n'],k=lab,g=gr,a=ad,p=ph,r=round(3-2*cf,2))
    idx(r['n'],lab,r['g'],a=ad,p=ph,g=gr)
print(cn)
for r in rd('division'):
    if r['subtype'] in('locality','neighborhood','macrohood') and r['n']:
        pop=r['population'] or 0;add('town',r['g'],8 if r['class']=='town' else 10 if r['class']=='village' else 12,n=r['n'],r={'town':1,'village':2}.get(r['class'],3));idx(r['n'],'Town',r['g'])
# --- trees: mapped ones, plus low-poly fill where the photo shows dense vegetation near roads, trails, buildings
Z15=(3672,28608)
TR=os.environ.get('TREES')!='skip'
if TR:
 rng=np.random.default_rng(7);pts=[(p.x,p.y) for p in trees]
 A=np.load('data/m16.npy',mmap_mode='r');n15=2**16*256
 wt=STRtree(woods);near=STRtree(seglines+bl);bt=STRtree([b.buffer(3) for b in bl]);st=STRtree([s.buffer(5.5) for s in seglines])
 D=np.load('data/dem14.npy',mmap_mode='r')
 SPC=float(os.environ.get('SPC',24))
 xs=np.arange(BB[0]*KX,BB[2]*KX,SPC);ys=np.arange(BB[1]*KY,BB[3]*KY,SPC)
 X,Y=np.meshgrid(xs,ys);X=(X+rng.uniform(-.45,.45,X.shape)*SPC).ravel();Y=(Y+rng.uniform(-.45,.45,Y.shape)*SPC).ravel()
 lo,la=X/KX,Y/KY
 px=((lo+180)/360*n15-Z15[0]*256).astype(int);py=((1-np.arcsinh(np.tan(np.radians(la)))/np.pi)/2*n15-Z15[1]*256).astype(int)
 ok=(px>=0)&(py>=0)&(px<A.shape[1])&(py<A.shape[0]);px=px.clip(0,A.shape[1]-1);py=py.clip(0,A.shape[0]-1)
 c=np.zeros((len(px),3),int)
 o=np.argsort(py);c[o]=np.asarray(A)[py[o],px[o]]
 R,Gc,Bc=c.T;elev=np.asarray(D)[(py//4),(px//4)]
 ok&=(Gc>Bc+3)&(Gc>=R-2)&(R+Gc+Bc<205)&(R+Gc+Bc>50)&(elev>.5)
 X,Y=X[ok],Y[ok];P=shapely.points(X,Y)
 i,_=near.query(P,predicate='dwithin',distance=float(os.environ.get('NEAR',90)));k=np.zeros(len(P),bool);k[i]=1
 for t in(bt,st):
     i,_=t.query(P,predicate='within');k[i]=0
 pts+=list(zip(X[k]/KX,Y[k]/KY));print('trees mapped',len(trees),'filled',int(k.sum()))
 COL=['#3f6b35','#4c7a3c','#355f33','#5a8443','#466f3a']
 for x,y in pts:
     s=rng.uniform(.75,1.3);a0=rng.uniform(0,1);cl=COL[rng.integers(5)]
     for rad,b,h in((3.1*s,1.6*s,5.2*s),(1.8*s,5.2*s,8*s)):
         add('tree',shapely.Polygon([(x+rad*math.cos(a0+t*math.pi/3)/KX,y+rad*math.sin(a0+t*math.pi/3)/KY) for t in range(6)]),15,h=round(h,1),b=round(b,1),k=cl)
S=[s for i,s in enumerate(S)]
u={};
for s in S:u.setdefault((s[0].lower(),s[1],round(s[2],2),round(s[3],2)),s)
json.dump(list(u.values()),open('app/search.json','w'),separators=(',',':'),ensure_ascii=False);print('search',len(u),Counter(s[1] for s in u.values()).most_common(12))
os.makedirs('data/v',exist_ok=True);a=[] if TR else ['-L','tree:data/v/tree.geojsonl']
for l,f_ in out.items():
    with open(f'data/v/{l}.geojsonl','w') as h:
        for x in f_:h.write(json.dumps(x,ensure_ascii=False)+'\n')
    a+=['-L',f'{l}:data/v/{l}.geojsonl'];print(l,len(f_))
subprocess.run(['tippecanoe','-q','-f','-o','data/v.mbtiles','-Z8','-z15','-r1','--no-feature-limit','--no-tile-size-limit','--no-tiny-polygon-reduction','--simplify-only-low-zooms','-b8',*a],check=True)
print('v MB',os.path.getsize('data/v.mbtiles')/1e6)
