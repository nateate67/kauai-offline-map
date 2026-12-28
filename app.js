'use strict';
const $=s=>document.querySelector(s), esc=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt()+';');
const KAUAI=[[-160.05,21.68],[-159.05,22.42]], HOME={center:[-159.525,22.03],zoom:10,pitch:50,bearing:0};
const ls={get(k,d){try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch{}}};
const params=new URLSearchParams(location.search);
const installed=navigator.standalone===true||matchMedia('(display-mode: standalone)').matches;
const isIOS=/iP(hone|ad|od)/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);

/* ---------- storage: ~1 MB chunks in IndexedDB ---------- */
let dbp;
function db(){return dbp||=new Promise((ok,no)=>{const r=indexedDB.open('kauai',1);r.onupgradeneeded=()=>r.result.createObjectStore('c');r.onsuccess=()=>{r.result.onclose=()=>dbp=null;ok(r.result)};r.onerror=()=>{dbp=null;no(r.error)}})}
async function tx(mode,f){const d=await db();return new Promise((ok,no)=>{const t=d.transaction('c',mode),q=f(t.objectStore('c'));t.oncomplete=()=>ok(q&&q.result);t.onerror=t.onabort=()=>no(t.error||Error('Storage failed'))})}
let IDX,HD=null,HDsaved=null;
const mem=new Map(),pend=new Map();
async function chunk(n){
  if(mem.has(n)){const v=mem.get(n);mem.delete(n);mem.set(n,v);return v}
  if(!pend.has(n))pend.set(n,(async()=>{
    try{
      const v=await tx('readonly',s=>s.get(n));
      if(!v)throw Error('Missing map piece '+n);
      mem.set(n,v);while(mem.size>30)mem.delete(mem.keys().next().value);
      return v;
    }finally{pend.delete(n)}
  })());
  return pend.get(n);
}
async function tile(k,raw){
  const I=IDX.tiles[k]?IDX:HD,e=I?.tiles[k];if(!e)return null;
  const b=new Uint8Array(await chunk(I.files[e[0]][0]),e[1],e[2]);return raw?gunzip(b):b;
}
async function gunzip(b){return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()}

/* ---------- tile protocol ---------- */
const FLAT=Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAIAAADTED8xAAACvElEQVR4nO3TMQEAIAzAMED5pCNjRxMFfXrnQNfbDoBNBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxAmgFIMwBpBiDNAKQZgDQDkGYA0gxA2gfEPAKAiZTlsQAAAABJRU5ErkJggg=='),c=>c.charCodeAt());   // elevation tile for open sea: 0 m everywhere
const seaTile=(()=>{let p;return()=>p||=new Promise(r=>{const c=document.createElement('canvas');c.width=c.height=8;const x=c.getContext('2d');x.fillStyle=SEA;x.fillRect(0,0,8,8);c.toBlob(b=>r(b.arrayBuffer()),'image/png')})})();
const SEA='#143a5c';
maplibregl.addProtocol('k',async q=>{
  const [k,z,x,y]=q.url.slice(4).split('/'),Z=+z,X=+x,Y=+y;
  let b=await tile(`${k}/${z}/${x}/${y}`);
  if(k==='v')return{data:b?await gunzip(b):new ArrayBuffer(0)};
  if(b)return{data:b.slice().buffer};
  if(k==='t')return{data:FLAT.slice().buffer};
  // no photo at this zoom here: enlarge the nearest coarser one
  for(let d=1;d<=Z-8;d++){
    b=await tile(`s/${Z-d}/${X>>d}/${Y>>d}`);if(!b)continue;
    const im=await createImageBitmap(new Blob([b])),n=im.width/2**d;
    if(n<2)break;
    const c=document.createElement('canvas');c.width=c.height=256;const g=c.getContext('2d');g.imageSmoothingQuality='high';
    g.drawImage(im,(X%2**d)*n,(Y%2**d)*n,n,n,0,0,256,256);im.close();
    return{data:await new Promise(r=>c.toBlob(o=>r(o.arrayBuffer()),'image/jpeg',.9))};
  }
  return{data:(await seaTile()).slice(0)};
});

/* ---------- download ---------- */
const mb=b=>Math.round(b/1e6)+' MB';
async function missing(ix){const have=new Set(await tx('readonly',s=>s.getAllKeys()));return ix.files.filter(f=>!have.has(f[0]))}
const sum=l=>l.reduce((a,f)=>a+f[1],0);
let abort=false;
async function download(list,onp){
  const total=sum(list),q=[...list];let done=0;onp(0,total);
  const work=async()=>{
    while(q.length&&!abort){
      const[n,len]=q.shift();
      for(let t=0;;t++){
        try{
          const r=await fetch(`d/${n}.bin`,{cache:'no-store'});if(!r.ok)throw Error('Server answered '+r.status);
          const b=await r.arrayBuffer();if(b.byteLength!==len)throw Error('Incomplete piece');
          await tx('readwrite',s=>s.put(b,n));break;
        }catch(e){if(e?.name==='QuotaExceededError'){abort=true;throw e}if(t>=5||abort)throw e;await new Promise(r=>setTimeout(r,700*2**t))}
      }
      done+=len;onp(done,total);
    }
  };
  await Promise.all(Array.from({length:5},work));
}
async function prune(...ix){const ok=new Set(['idx','hd',...ix.filter(Boolean).flatMap(x=>x.files.map(f=>f[0]))]);for(const k of await tx('readonly',s=>s.getAllKeys()))if(!ok.has(k))await tx('readwrite',s=>s.delete(k))}
async function shellReady(){
  if(!('serviceWorker'in navigator))throw Error('This browser cannot store the app. Open it in Safari.');
  await navigator.serviceWorker.register('sw.js',{updateViaCache:'none'});
  await navigator.serviceWorker.ready;
}
const step=h=>{$('#step').innerHTML=h};
async function boot(){
  if(!installed&&!params.has('browser')&&!ls.get('browserOK')&&isIOS){
    step(`<p>Put it on your Home Screen first. The map is saved inside the Home Screen app, not in Safari.</p>
    <ol><li>Tap the <b>Share</b> button in Safari.</li><li>Choose <b>Add to Home Screen</b>, then <b>Add</b>.</li><li>Open <b>Kauai Map</b> from your Home Screen while still on Wi-Fi.</li></ol>`);
    return;
  }
  let sw,base,hd;
  try{sw=shellReady();sw.catch(()=>{});[base,hd]=await Promise.all(['index.json','index-hd.json'].map(u=>fetch(u).then(r=>r.json())))}catch(e){step(`<p>Couldn't load the map list. Connect to Wi-Fi and open the app again.</p><p class="note">${esc(e.message)}</p>`);return}
  let mb1,mh,old=null,oldHd=null;
  try{
    mb1=await missing(base);mh=await missing(hd);
    // A saved index stays in use until every piece of its replacement is on the phone, so a half-finished update never blanks the map.
    if(mb1.length){old=await tx('readonly',s=>s.get('idx'));for(const u of['index-v2.json','index-v1.json'])if(!old)old=await fetch(u).then(r=>r.json()).then(async o=>(await missing(o)).length?null:o).catch(()=>null);if(old&&(await missing(old)).length)old=null}
    if(mh.length){oldHd=await tx('readonly',s=>s.get('hd'));if(oldHd&&(await missing(oldHd)).length)oldHd=null}
  }catch(e){step(`<p>This phone isn't letting the app store data. Turn off Private Browsing and try again.</p><p class="note">${esc(e.message)}</p>`);return}
  const use=()=>{IDX=mb1.length?old:base;HD=mh.length?oldHd:hd;start()};
  const can=!mb1.length||old;
  if(!mb1.length)await tx('readwrite',s=>s.put(base,'idx'));
  if(!mh.length)await tx('readwrite',s=>s.put(hd,'hd'));
  const ask=params.get('get')==='hd'||sessionStorage.getItem('hd');sessionStorage.removeItem('hd');
  if(!mb1.length&&!mh.length||can&&!navigator.onLine||!mb1.length&&ls.get('noHd')===hd.bytes&&!ask){use();return}
  const all=[...mb1,...mh];
  step(`<p>${can?'The photorealistic map is ready to download.':'Save the whole island to this phone.'} Do this on Wi-Fi.</p>
  <button class="btn" id="go">Photorealistic map, ${mb(sum(all))}</button>
  ${mb1.length?`<button class="btn alt" id="lite">${can?'Update without close-up detail':'Smaller map'}, ${mb(sum(mb1))}</button>`:''}
  ${can?'<button class="btn alt" id="skip">Not now</button>':''}
  <p class="note">Photorealistic adds 2-foot aerial photos and textured 3D buildings and trees. Keep the app open until it finishes. If it stops, reopen it and it carries on where it left off.</p>`);
  if(can)$('#skip').onclick=()=>{if(!mb1.length)ls.set('noHd',hd.bytes);use()};
  const run=async(list,withHd)=>{
    abort=false;step(`<p id="t">Saving Kauai to this phone</p><div class="bar"><i></i></div><p class="note" id="n"></p>`);
    let lock;try{lock=await navigator.wakeLock?.request('screen')}catch{}
    try{
      try{await navigator.storage?.persist?.()}catch{}
      await download(list,(d,t)=>{$('.bar i').style.width=100*d/t+'%';$('#n').textContent=`${mb(d)} of ${mb(t)}`});
      $('#t').textContent='Checking the saved copy';
      await sw;
      mb1=await missing(base);mh=await missing(hd);if(mb1.length||withHd&&mh.length)throw Error(mb1.length+mh.length+' pieces did not save');
      await tx('readwrite',s=>s.put(base,'idx'));if(!mh.length)await tx('readwrite',s=>s.put(hd,'hd'));
      if(!withHd)ls.set('noHd',hd.bytes);
      await prune(base,mh.length?oldHd:hd);lock?.release?.();
      step(`<p><b>Saved.</b> The map now works without internet.</p><ol><li>Tap <b>Open the map</b>, then the location button at the bottom right, and allow location.</li><li>Turn on Airplane Mode and open the app again to check it before you leave.</li></ol><button class="btn" id="open">Open the map</button>`);
      $('#open').onclick=use;
    }catch(e){
      lock?.release?.();abort=true;
      step(`<p>${e?.name==='QuotaExceededError'?'There isn\'t enough free space on this phone.':'The download stopped before it finished.'} What was saved is kept.</p><p class="note">${esc(e.message)}</p><button class="btn" id="go2">Try again</button>${can?'<button class="btn alt" id="keep">Use the map I have</button>':''}`);
      $('#go2').onclick=()=>{sessionStorage.setItem('hd',1);boot()};if(can)$('#keep').onclick=use;
    }
  };
  $('#go').onclick=()=>run(all,true);if(mb1.length)$('#lite').onclick=()=>run(mb1,false);
}

/* ---------- map ---------- */
let map,places=[],routes,me=null,follow=false,watch=null,meMk,pinMk,heading=null,sel=null;
const PAPER='#fffdf8',reg=['Noto Sans Regular'],med=['Noto Sans Medium'],ital=['Noto Sans Italic'];
const wid=(...a)=>['interpolate',['exponential',2],['zoom'],...a];
const mw=(m,min)=>['interpolate',['exponential',2],['zoom'],10,min*.45,13,min,15,Math.max(min*1.6,m*.23),20,m*7.2];
const cls=(...c)=>['in',['get','c'],['literal',c]];
const halo=(c='#0b2a31',w=1.4)=>({'text-halo-color':c,'text-halo-width':w});
function style(){
  const base=location.href.replace(/[?#].*/,'').replace(/[^/]*$/,'');
  const road=(id,f,color,m,min,minz=8)=>({id,type:'line',source:'v','source-layer':'road',minzoom:minz,filter:f,layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':color,'line-width':mw(m,min),'line-opacity':HD?['interpolate',['linear'],['zoom'],14,1,16.3,id.endsWith('case')?0:.3]:1}});
  const L=[];
  for(const[k,m,min,z]of[['service',4,.7,14],['minor',7,1,11],['mid',9,1.5,9],['major',12,2.2,8]])L.push(road(k+'-case',cls(k),'#2b3336',m+2.2,min+1.3,z));
  L.push({id:'track',type:'line',source:'v','source-layer':'road',minzoom:11,filter:cls('track'),paint:{'line-color':'#d9b27c','line-width':mw(4,1),'line-dasharray':[3,1.2]}});
  L.push({id:'foot-case',type:'line',source:'v','source-layer':'road',minzoom:12,filter:cls('foot'),paint:{'line-color':'#3a1d10','line-opacity':HD?.25:.6,'line-width':['interpolate',['linear'],['zoom'],12,2.4,17,5]}});
  L.push({id:'foot',type:'line',source:'v','source-layer':'road',minzoom:12,filter:cls('foot'),paint:{'line-color':'#ffcf8a','line-opacity':HD?.75:1,'line-width':['interpolate',['linear'],['zoom'],12,1.3,17,HD?2:3],'line-dasharray':[2,1.3]}});
  for(const[k,c,m,min,z]of[['service','#d5d3cc',4,.7,14],['minor','#f6f3ea',7,1,11],['mid','#ffe9a8',9,1.5,9],['major','#ffc64a',12,2.2,8]])L.push(road(k,cls(k),c,m,min,z));
  const poi=(id,g,color,z)=>({id,type:'symbol',source:'v','source-layer':'poi',minzoom:z,filter:['==',['get','g'],g],
    layout:{'icon-image':'dot-'+g,'icon-size':['interpolate',['linear'],['zoom'],12,.38,17,.62],'text-field':['get','n'],'text-font':med,'text-size':['interpolate',['linear'],['zoom'],13,11,17,13.5],'text-anchor':'top','text-offset':[0,.75],'text-max-width':9,'text-optional':true,'symbol-sort-key':['get','r'],'icon-padding':3},paint:{'text-color':'#fff',...halo('#1b2b2f',1.5)}});
  return{version:8,glyphs:base+'fonts/{fontstack}/{range}.pbf',
    sources:{
      s:{type:'raster',tiles:['k://s/{z}/{x}/{y}'],tileSize:HD?128:256,minzoom:8,maxzoom:HD?18:IDX.sz||15,attribution:IDX.credit||''},
      t:{type:'raster-dem',tiles:['k://t/{z}/{x}/{y}'],tileSize:256,minzoom:9,maxzoom:HD?15:14,encoding:'terrarium'},
      h:{type:'raster-dem',tiles:['k://t/{z}/{x}/{y}'],tileSize:256,minzoom:9,maxzoom:13,encoding:'terrarium'},
      v:{type:'vector',tiles:['k://v/{z}/{x}/{y}'],minzoom:8,maxzoom:15},
      route:{type:'geojson',data:fc()},acc:{type:'geojson',data:fc()}
    },
    sky:{'sky-color':'#5fb0dc','horizon-color':'#d9eef5','fog-color':'#cfe6ee','sky-horizon-blend':.6,'horizon-fog-blend':.6,'fog-ground-blend':.85,'atmosphere-blend':0},
    light:{anchor:'map',position:[1.3,235,42],intensity:.38},
    layers:[
      {id:'bg',type:'background',paint:{'background-color':SEA}},
      {id:'photo',type:'raster',source:'s',paint:{'raster-fade-duration':120,'raster-saturation':0}},
      {id:'plain',type:'background',layout:{visibility:'none'},paint:{'background-color':'#cfe3c4'}},
      {id:'shade',type:'hillshade',source:'h',paint:{'hillshade-exaggeration':HD?.08:.22,'hillshade-shadow-color':'#0b2430','hillshade-highlight-color':'#fff7dc'}},
      {id:'ground',type:'fill',source:'v','source-layer':'ground',filter:['!',cls('beach')],minzoom:12,paint:{'fill-color':['match',['get','c'],'water','#2f7f95','pool','#46c3dd','fair','#7dbb56','green','#a0d873','pitch','#79b25f','pier','#b99a72','park','#7d8488','air','#6b7378','#888'],'fill-opacity':['interpolate',['linear'],['zoom'],12,.15,16,HD?0:['match',['get','c'],['pool','pier'],.9,.5]]}},
      {id:'beach',type:'fill',source:'v','source-layer':'ground',filter:cls('beach'),paint:{'fill-color':'#f7dfa6','fill-opacity':HD?['interpolate',['linear'],['zoom'],10,.5,13,0]:['interpolate',['linear'],['zoom'],10,.8,14,.45,17,.3]}},
      {id:'stream',type:'line',source:'v','source-layer':'stream',minzoom:11,paint:{'line-color':'#58b7d3','line-opacity':HD?.35:.75,'line-width':wid(11,.6,15,1.6,20,14)}},
      ...L,
      {id:'acc',type:'fill',source:'acc',paint:{'fill-color':'#1f7cff','fill-opacity':.16,'fill-outline-color':'#1f7cff'}},
      {id:'route-case',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#fff','line-width':['interpolate',['linear'],['zoom'],10,7,17,15]}},
      {id:'route',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#d6247a','line-width':['interpolate',['linear'],['zoom'],10,4.5,17,10]}},
      ...(HD?[]:[{id:'trees',type:'fill-extrusion',source:'v','source-layer':'tree',minzoom:15.4,paint:{'fill-extrusion-color':['get','k'],'fill-extrusion-height':['get','h'],'fill-extrusion-base':['get','b'],'fill-extrusion-opacity':1}},
      {id:'buildings',type:'fill-extrusion',source:'v','source-layer':'building',minzoom:13,paint:{'fill-extrusion-color':['get','k'],'fill-extrusion-height':['get','h'],'fill-extrusion-base':['get','b'],'fill-extrusion-opacity':1}}]),
      {id:'l-stream',type:'symbol',source:'v','source-layer':'stream',minzoom:13,filter:['has','n'],layout:{'symbol-placement':'line','text-field':['get','n'],'text-font':ital,'text-size':12},paint:{'text-color':'#c5f0ff',...halo()}},
      {id:'l-road',type:'symbol',source:'v','source-layer':'road',minzoom:12,filter:['has','n'],layout:{'symbol-placement':'line','symbol-spacing':320,'text-field':['get','n'],'text-font':med,'text-size':['interpolate',['linear'],['zoom'],12,10.5,17,14],'text-max-angle':35},paint:{'text-color':'#fff',...halo('#22292b',1.7)}},
      {id:'l-ref',type:'symbol',source:'v','source-layer':'road',minzoom:9,filter:['all',['has','ref'],cls('major','mid')],layout:{'symbol-placement':'line','symbol-spacing':380,'text-field':['get','ref'],'text-font':med,'text-size':11,'text-rotation-alignment':'viewport','text-pitch-alignment':'viewport','icon-image':'shield','icon-text-fit':'both','icon-text-fit-padding':[2,5,2,5],'icon-rotation-alignment':'viewport','icon-pitch-alignment':'viewport'},paint:{'text-color':'#1a2a2e'}},
      poi('p-svc','svc','#5b6b88',14.5),poi('p-shop','shop','#7a55b5',13.5),poi('p-stay','stay','#3b62b5',13.5),poi('p-food','food','#dd6b20',13.5),poi('p-out','out','#1d8a5b',12.5),poi('p-health','health','#c9302c',13),poi('p-fuel','fuel','#333',12.5),
      {id:'l-nature',type:'symbol',source:'v','source-layer':'nature',minzoom:10,layout:{'text-field':['case',['all',['==',['get','c'],'peak'],['has','e']],['concat','▲ ',['get','n'],'\n',['to-string',['round',['*',['get','e'],3.281]]],' ft'],['get','n']],'text-font':ital,'text-size':['interpolate',['linear'],['zoom'],10,11.5,16,15],'text-max-width':8},paint:{'text-color':['match',['get','c'],'beach','#ffe9ad','fall','#c5f0ff','water','#c5f0ff','park','#d6ffc2','#fff'],...halo('#0b2a31',1.6)}},
      {id:'l-town',type:'symbol',source:'v','source-layer':'town',minzoom:8,maxzoom:16,layout:{'text-field':['get','n'],'text-font':med,'text-size':['interpolate',['linear'],['zoom'],9,['match',['get','r'],1,14,12],14,['match',['get','r'],1,21,17]],'symbol-sort-key':['get','r'],'text-max-width':8},paint:{'text-color':'#fff',...halo('#0b2a31',2)}}
    ]};
}
const fc=(...f)=>({type:'FeatureCollection',features:f});
const POI={food:'#dd6b20',shop:'#7a55b5',fuel:'#22292b',stay:'#3b62b5',health:'#c9302c',out:'#1d8a5b',svc:'#5b6b88'};
const GLYPH={ // tiny white pictograms, drawn on a 24 grid
  food:'M8 5v6M6 5v4q0 2 2 2t2-2V5M8 11v8M16 5q-2 1-2 6h2V5v14',shop:'M6 9h12l-1 10H7zM9 9q0-4 3-4t3 4',fuel:'M7 19V6h7v13M6 19h9M8.5 9h4M14 10l3 2v5',stay:'M5 18V7M5 15h14v3M19 15v-3H9v3',health:'M12 6v12M6 12h12',out:'M12 5l5 7h-3l4 5H6l4-5H7zM12 17v3',svc:'M12 7v.5M12 11v6'};
function icons(){
  for(const g in POI){const c=document.createElement('canvas');c.width=c.height=96;const x=c.getContext('2d');x.beginPath();x.arc(48,48,42,0,7);x.fillStyle=POI[g];x.fill();x.lineWidth=6;x.strokeStyle='#fff';x.stroke();x.translate(12,12);x.scale(3,3);x.lineWidth=2.1;x.lineCap=x.lineJoin='round';x.stroke(new Path2D(GLYPH[g]));map.addImage('dot-'+g,x.getImageData(0,0,96,96),{pixelRatio:2})}
  const c=document.createElement('canvas');c.width=c.height=32;const x=c.getContext('2d');x.fillStyle='#fff';x.strokeStyle='#22292b';x.lineWidth=3;x.beginPath();x.rect(3,3,26,26);x.fill();x.stroke();
  map.addImage('shield',x.getImageData(0,0,32,32),{pixelRatio:2,stretchX:[[8,24]],stretchY:[[8,24]],content:[5,5,27,27]});
}
const SW={photo:['Satellite photo',['photo']],bld:['3D buildings',['buildings']],tree:['Trees',['trees']],road:['Roads and trails',['service-case','minor-case','mid-case','major-case','track','foot-case','foot','service','minor','mid','major','l-road','l-ref']],poi:['Places',['p-svc','p-shop','p-stay','p-food','p-out','p-health','p-fuel']]};
let on=Object.assign({photo:1,bld:1,tree:1,road:1,poi:1},ls.get('layers',{}));
let mesh;
function applyLayers(){if(mesh){mesh.show={bld:on.bld,tree:on.tree};map.triggerRepaint()}for(const k in SW)for(const l of SW[k][1])if(map.getLayer(l))map.setLayoutProperty(l,'visibility',on[k]?'visible':'none');map.setLayoutProperty('plain','visibility',on.photo?'none':'visible')}
let started=false;
async function start(){
  if(started)return;started=true;
  $('#setup').hidden=true;
  // If the detailed version ran this phone out of memory twice in a row, open the lighter one so there is always a working map.
  const bad=ls.get('crash',0);
  if(HD&&(bad>=2||ls.get('hdOff'))){HDsaved=HD;HD=null;if(bad>=2){ls.set('hdOff',1);ls.set('crash',0);setTimeout(()=>toast('Close-up detail was turned off because the app kept closing. You can turn it back on under Layers.',9000),1500)}}
  else if(HD){ls.set('crash',bad+1);const ok=()=>ls.set('crash',0);setTimeout(ok,20000);addEventListener('pagehide',ok);document.addEventListener('visibilitychange',()=>document.hidden&&ok())}
  [places,routes]=await Promise.all(['search.json','routes.json'].map(u=>fetch(u).then(r=>r.json()).catch(()=>null)));
  places=places||[];
  maplibregl.setWorkerUrl('maplibre-gl-csp-worker.js');
  map=window.map=new maplibregl.Map({container:'map',style:style(),...HOME,...ls.get('view',{}),maxBounds:KAUAI,minZoom:8.5,maxZoom:HD?20.5:19.5,maxPitch:76,attributionControl:false,canvasContextAttributes:{antialias:true},pixelRatio:Math.min(devicePixelRatio,2),maxTileCacheZoomLevels:3,fadeDuration:150});
  map.addControl(new maplibregl.ScaleControl({unit:'imperial'}),'bottom-left');
  map.touchZoomRotate.enable();
  map.on('error',e=>console.warn('map',e.error?.message));
  map.on('style.load',icons);
  map.on('load',()=>{if(HD){mesh=window.mesh=new MeshLayer(tile);map.addLayer(mesh,'l-stream')}map.setTerrain({source:'t',exaggeration:1});applyLayers();window.ready=true});
  map.on('moveend',()=>{const c=map.getCenter();ls.set('view',{center:[c.lng,c.lat],zoom:map.getZoom(),pitch:map.getPitch(),bearing:map.getBearing()})});
  map.on('rotate',()=>{$('#needle').style.transform=`rotate(${-map.getBearing()}deg)`;turn()});
  map.on('pitchend',()=>{$('#b-3d').textContent=map.getPitch()>15?'2D':'3D'});
  map.on('dragstart',()=>setFollow(false));
  map.on('click',e=>{
    closeAll();
    const r=14,f=map.queryRenderedFeatures([[e.point.x-r,e.point.y-r],[e.point.x+r,e.point.y+r]],{layers:[...SW.poi[1],'l-nature','l-town']})[0];
    if(f){const p=f.properties;show([p.n,p.k||{beach:'Beach',peak:'Peak',fall:'Waterfall',water:'Water',park:'Park',land:'Landform'}[p.c]||'Town',...f.geometry.coordinates,{a:p.a,p:p.p}])}
  });
  map.on('contextmenu',e=>drop(e.lngLat));
  let lp;map.on('touchstart',e=>{clearTimeout(lp);if(e.points.length===1)lp=setTimeout(()=>drop(e.lngLat),600)});
  for(const t of['touchend','touchmove','touchcancel','movestart'])map.on(t,()=>clearTimeout(lp));
  ui();
}
function drop(l){show(['Dropped pin','Pin',+l.lng.toFixed(5),+l.lat.toFixed(5),{pin:1}])}

/* ---------- interface ---------- */
let tt;function toast(m,ms=5000){const t=$('#toast');t.textContent=m;t.hidden=false;clearTimeout(tt);tt=setTimeout(()=>t.hidden=true,ms)}
function closeAll(){$('#layers').hidden=$('#card').hidden=$('#results').hidden=true;$('#q').blur()}
const rad=Math.PI/180;
function dist(a,b){const x=(b[0]-a[0])*rad*Math.cos((a[1]+b[1])/2*rad),y=(b[1]-a[1])*rad;return Math.hypot(x,y)*6371008}
const far=m=>m<160?Math.round(m*3.281/10)*10+' ft':(m/1609.34).toFixed(m<16093?1:0)+' mi';
const isle=p=>p[0]>-159.85&&p[0]<-159.23&&p[1]>21.82&&p[1]<22.28;
const saved=()=>ls.get('saved',[]);
const norm=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[ʻʼ‘’'`]/g,'').toLowerCase();
const CH=[['Beaches',p=>p[1]==='Beach'],['Food',p=>p[4].g==='food'],['Gas',p=>p[4].g==='fuel'],['Trails',p=>p[1]==='Trail'],['Viewpoints',p=>p[1]==='Viewpoint'],['Waterfalls',p=>p[1]==='Waterfall'],['Groceries',p=>/grocer|supermarket/i.test(p[1])],['Medical',p=>p[4].g==='health'],['Restrooms',p=>p[1]==='Restroom'],['Saved',null]];
function results(l){
  const o=me&&isle(me)?me:map.getCenter().toArray(),b=$('#results');
  b.innerHTML=l.length?l.slice(0,60).map((p,i)=>`<button data-i="${i}"><span><b>${esc(p[0])}</b><small>${esc(p[1])}${p[4]?.a?', '+esc(p[4].a):''}</small></span><small class="d">${far(dist(o,[p[2],p[3]]))}</small></button>`).join(''):'<p>Nothing found on Kauai with that name.</p>';
  b.hidden=false;b.scrollTop=0;b.onclick=e=>{const t=e.target.closest('button');if(!t)return;closeAll();const p=l[+t.dataset.i];show(p);go(p)};
}
function near(l){const o=me&&isle(me)?me:map.getCenter().toArray();return l.map(p=>[dist(o,[p[2],p[3]]),p]).sort((a,b)=>a[0]-b[0]).map(x=>x[1])}
function go(p){setFollow(false);map.flyTo({center:[p[2],p[3]],...(/Trail|Peak|Hill|Landform|Waterfall|Park|Viewpoint|Beach|Bay|Point/.test(p[1])?{zoom:14,pitch:Math.min(map.getPitch(),45)}:{zoom:Math.max(map.getZoom(),p[1]==='Town'?13.5:15.8)}),duration:1600})}
function ui(){
  for(const p of places)p.push(norm(p[0]));
  $('#chips').innerHTML=CH.map((c,i)=>`<button data-i="${i}">${c[0]}</button>`).join('');
  $('#chips').onclick=e=>{const t=e.target.closest('button');if(!t)return;const was=t.classList.contains('on');document.querySelectorAll('#chips .on').forEach(x=>x.classList.remove('on'));closeAll();if(was)return;t.classList.add('on');const c=CH[t.dataset.i];
    if(!c[1]&&!saved().length)return toast('Nothing saved yet. Tap a place, then Save. Hold a finger on the map to drop a pin.');
    results(near(c[1]?places.filter(p=>c[1](p)):saved()))};
  $('#q').oninput=e=>{const q=norm(e.target.value.trim());if(q.length<2){$('#results').hidden=true;return}
    const s=[];for(const p of places){const n=p[5],i=n.indexOf(q);if(i>=0)s.push([i===0?0:n[i-1]===' '?1:2,p]);else if(q.length>3&&p[1].toLowerCase().startsWith(q))s.push([1.5,p])}
    const o=near(s.map(x=>x[1])),rk=new Map(s.map(x=>[x[1],x[0]+(x[1][1]==='Town'?-.5:0)]));results(o.sort((a,b)=>rk.get(a)-rk.get(b)))};
  $('#q').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
  $('#b-north').onclick=()=>map.easeTo({bearing:0});
  $('#b-3d').onclick=()=>{map.easeTo({pitch:map.getPitch()>15?0:62,duration:700})};
  $('#b-loc').onclick=locate;
  $('#b-layers').onclick=()=>{const p=$('#layers'),h=p.hidden;closeAll();p.hidden=!h;if(h){p.innerHTML='<button class="x" aria-label="Close">×</button><h2>Show on map</h2>'+Object.keys(SW).map(k=>`<label class="sw">${SW[k][0]}<input type="checkbox" data-k="${k}" ${on[k]?'checked':''}></label>`).join('')+`<p class="sub">${HD?'3D buildings and trees appear when you zoom in close. Heights are measured along the coast and estimated elsewhere. Windows are illustrative.':'Trees and roof shapes appear when you zoom in close. Many trees are placed by estimate.'}</p>${HD||HDsaved?`<button class="btn" id="hdsw">${HD?'Use the lighter map':'Turn on photorealistic detail'}</button>`:'<button class="btn" id="gethd">Get the photorealistic map</button>'}<p class="sub">${IDX.credit||''}</p>`;p.querySelector('.x').onclick=closeAll;const w=$('#hdsw');if(w)w.onclick=()=>{ls.set('hdOff',HD?1:0);ls.set('crash',0);location.reload()};const h=$('#gethd');if(h)h.onclick=()=>{if(!navigator.onLine)return toast('Connect to Wi-Fi first.');sessionStorage.setItem('hd',1);location.reload()}}};
  $('#layers').onchange=e=>{on[e.target.dataset.k]=e.target.checked?1:0;ls.set('layers',on);applyLayers()};
  if(ls.get('gps'))locate();
}
function show(p){
  sel=p;clearRoute();const e=p[4]||{},at=[p[2],p[3]],is=saved().some(s=>s[2]===p[2]&&s[3]===p[3]);
  pinMk?.remove();const el=document.createElement('div');el.innerHTML='<svg width="34" height="44" viewBox="0 0 34 44"><path d="M17 43C17 43 32 27 32 16A15 15 0 0 0 2 16C2 27 17 43 17 43Z" fill="#e4572e" stroke="#fff" stroke-width="2.5"/><circle cx="17" cy="16" r="5.5" fill="#fff"/></svg>';
  pinMk=new maplibregl.Marker({element:el,anchor:'bottom'}).setLngLat(at).addTo(map);
  const elev=map.queryTerrainElevation?.(at),c=$('#card');
  c.innerHTML=`<button class="x" aria-label="Close">×</button><h2>${esc(p[0])}</h2><p class="sub">${esc(p[1])}${me?' · '+far(dist(me,at))+' away':''}${elev>1?' · '+Math.round(elev*3.281).toLocaleString()+' ft elevation':''}</p>
  ${e.a?`<p>${esc(e.a)}</p>`:''}${e.pin?`<p class="sub">${p[3]}, ${p[2]}</p>`:''}<div id="r"></div>
  <div class="row"><button class="btn main" id="drive">Drive</button><button class="btn" id="walk">Walk</button><button class="btn" id="save">${is?'Remove':'Save'}</button>${e.p?`<a class="btn" href="tel:${esc(String(e.p).replace(/[^\d+]/g,''))}">Call</a>`:''}</div>`;
  c.hidden=false;
  c.querySelector('.x').onclick=()=>{closeAll();pinMk?.remove();clearRoute()};
  $('#drive').onclick=()=>route(p,false);$('#walk').onclick=()=>route(p,true);
  $('#save').onclick=()=>{let s=saved();if(is)s=s.filter(x=>!(x[2]===p[2]&&x[3]===p[3]));else s.push(p.slice(0,5));ls.set('saved',s);show(p);toast(is?'Removed':'Saved. Find it under Saved.',2500)};
}

/* ---------- location ---------- */
function setFollow(f){follow=f;$('#b-loc').classList.toggle('on',f)}
async function locate(){
  if(!('geolocation'in navigator))return toast('This phone is not offering location to the app.');
  if(watch!==null&&me){
    if(!isle(me))return toast('Your location works, but you are not on Kauai yet.');
    setFollow(true);map.easeTo({center:me,zoom:Math.max(map.getZoom(),15),duration:900});return;
  }
  const D=window.DeviceOrientationEvent;
  try{if(D?.requestPermission){if(await D.requestPermission()==='granted')addEventListener('deviceorientation',ori)}else addEventListener('deviceorientationabsolute',ori)}catch{}
  if(watch!==null)return;
  $('#b-loc').classList.add('wait');let first=true;
  watch=navigator.geolocation.watchPosition(p=>{
    $('#b-loc').classList.remove('wait');ls.set('gps',1);
    me=[p.coords.longitude,p.coords.latitude];window.me=me;
    if(!meMk){const el=document.createElement('div');el.className='me';el.innerHTML='<b></b><i></i>';meMk=new maplibregl.Marker({element:el}).setLngLat(me).addTo(map)}
    meMk.setLngLat(me);if(p.coords.speed>1.5&&p.coords.heading!=null&&!isNaN(p.coords.heading)&&heading==null){heading=p.coords.heading;turn();heading=null}
    const c=[];for(let i=0;i<=40;i++){const a=i*9*rad;c.push([me[0]+p.coords.accuracy*Math.cos(a)/(111320*Math.cos(me[1]*rad)),me[1]+p.coords.accuracy*Math.sin(a)/110700])}
    const s=()=>map.getSource('acc')?.setData(isle(me)?fc({type:'Feature',properties:{},geometry:{type:'Polygon',coordinates:[c]}}):fc());
    map.loaded()?s():map.once('idle',s);
    if(first){first=false;if(isle(me)){setFollow(true);map.easeTo({center:me,zoom:Math.max(map.getZoom(),15),duration:1200})}else toast('Location works. The blue dot will show once you are on Kauai.')}
    else if(follow)map.easeTo({center:me,duration:800});
  },e=>{
    $('#b-loc').classList.remove('wait');
    if(e.code===1){navigator.geolocation.clearWatch(watch);watch=null;toast('Location is off for this app. Go to Settings, Privacy & Security, Location Services, Safari Websites, and choose While Using.',9000)}
    else toast('No GPS fix yet. Without a signal the first fix can take a few minutes. Stay outside with a clear view of the sky.',7000);
  },{enableHighAccuracy:true,maximumAge:3000,timeout:60000});
}
function ori(e){const h=e.webkitCompassHeading??(e.absolute&&e.alpha!=null?360-e.alpha:null);if(h==null)return;heading=h+(screen.orientation?.angle||0);turn()}
function turn(){const b=meMk?.getElement().querySelector('b');if(b&&heading!=null){b.style.display='block';b.style.transform=`rotate(${heading-map.getBearing()}deg)`}}

/* ---------- offline routing (A*) ---------- */
let G;
function graph(){
  if(G||!routes)return G;
  const adj=Array.from({length:routes.n},()=>[]),pos=new Array(routes.n);
  const E=routes.e.map((e,i)=>{const f=e[6],c=[];let x=0,y=0;for(let j=0;j<f.length;j+=2){x+=f[j];y+=f[j+1];c.push([x/1e5-160,y/1e5+21])}
    pos[e[0]]=c[0];pos[e[1]]=c[c.length-1];adj[e[0]].push([i,1]);adj[e[1]].push([i,2]);return{a:e[0],b:e[1],d:e[2],s:e[3],w:e[4],n:e[5],c}});
  // roads that link up with the rest of the island: directions only start and end on these
  const main=ok=>{const p=pos.map((_,i)=>i),f=i=>{while(p[i]!==i)i=p[i]=p[p[i]];return i},n=new Map();E.forEach(e=>{if(ok(e))p[f(e.a)]=f(e.b)});E.forEach(e=>{if(ok(e)){const r=f(e.a);n.set(r,(n.get(r)||0)+1)}});let b,m=0;for(const[k,v]of n)if(v>m){m=v;b=k}return E.map(e=>ok(e)&&f(e.a)===b)};
  return G={adj,pos,E,car:main(e=>e.s&&e.w),foot:main(()=>true)};
}
const speed=(e,walk)=>walk?(e.s>60?3.5:4.5):e.s*.84;        // km/h, slowed for Kauai traffic
function snap(p,walk){ // closest point on a usable road
  let best=null;const kx=111320*Math.cos(p[1]*rad),ky=110700;
  G.E.forEach((e,i)=>{if(!(walk?G.foot:G.car)[i])return;
    let run=0;for(let j=1;j<e.c.length;j++){const a=e.c[j-1],b=e.c[j],ax=(a[0]-p[0])*kx,ay=(a[1]-p[1])*ky,dx=(b[0]-a[0])*kx,dy=(b[1]-a[1])*ky,l=dx*dx+dy*dy,t=l?Math.max(0,Math.min(1,-(ax*dx+ay*dy)/l)):0,m=Math.hypot(ax+t*dx,ay+t*dy),len=Math.sqrt(l);
      if(!best||m<best.m)best={m,i,j,at:run+t*len,p:[a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])]};run+=len}});
  return best;
}
function path(from,to,walk){
  graph();const A=snap(from,walk),B=snap(to,walk);if(!A||!B)return null;
  const E=G.E,can=(e,dir)=>walk||(e.s&&e.w&dir),V=walk?4.5:80,h=n=>dist(G.pos[n],B.p)/V;
  const g=new Map(),prev=new Map(),done=new Set(),heap=[];
  const push=(k,n)=>{let i=heap.push([k,n])-1;while(i){const p=i-1>>1;if(heap[p][0]<=heap[i][0])break;[heap[p],heap[i]]=[heap[i],heap[p]];i=p}};
  const pop=()=>{const r=heap[0],l=heap.pop();if(heap.length){heap[0]=l;let i=0;for(;;){let c=2*i+1;if(c>=heap.length)break;if(c+1<heap.length&&heap[c+1][0]<heap[c][0])c++;if(heap[i][0]<=heap[c][0])break;[heap[c],heap[i]]=[heap[i],heap[c]];i=c}}return r};
  const relax=(n,c,p)=>{if(c<(g.get(n)??1/0)){g.set(n,c);prev.set(n,p);push(c+h(n),n)}};
  const ea=E[A.i],eb=E[B.i],la=Math.min(A.at,ea.d),lb=Math.min(B.at,eb.d);let end=null,direct=1/0;
  if(A.i===B.i){const dir=lb>=la?1:2;if(can(ea,dir))direct=Math.abs(lb-la)/speed(ea,walk)}
  if(can(ea,1))relax(ea.b,(ea.d-la)/speed(ea,walk),['s',1]);
  if(can(ea,2))relax(ea.a,la/speed(ea,walk),['s',2]);
  let best=direct;
  while(heap.length){const[f,n]=pop();if(f>=best)break;if(done.has(n))continue;done.add(n);const c=g.get(n);
    if(n===eb.a&&can(eb,1)&&c+lb/speed(eb,walk)<best){best=c+lb/speed(eb,walk);end=[n,1]}
    if(n===eb.b&&can(eb,2)&&c+(eb.d-lb)/speed(eb,walk)<best){best=c+(eb.d-lb)/speed(eb,walk);end=[n,2]}
    for(const[i,dir]of G.adj[n]){const e=E[i];if(can(e,dir))relax(dir===1?e.b:e.a,c+e.d/speed(e,walk),[n,i,dir])}}
  if(best===1/0)return null;
  const cut=(e,a,b)=>{const o=[];let run=0;const lo=Math.min(a,b),hi=Math.max(a,b),at=d=>{let r=0;for(let j=1;j<e.c.length;j++){const l=dist(e.c[j-1],e.c[j]);if(r+l>=d||j===e.c.length-1){const t=l?Math.min(1,(d-r)/l):0;return[e.c[j-1][0]+t*(e.c[j][0]-e.c[j-1][0]),e.c[j-1][1]+t*(e.c[j][1]-e.c[j-1][1])]}r+=l}};
    o.push(at(lo));for(let j=1;j<e.c.length-1;j++){run+=dist(e.c[j-1],e.c[j]);if(run>lo&&run<hi)o.push(e.c[j])}o.push(at(hi));return a<=b?o:o.reverse()};
  const parts=[];let m=0;
  const add=(e,c,d)=>{parts.push([e.n,c,d]);m+=d};
  if(!end)add(ea,cut(ea,la,lb),Math.abs(lb-la));
  else{const chain=[];let n=end[0],p;while((p=prev.get(n))[0]!=='s'){chain.push(p);n=p[0]}
    add(ea,p[1]===1?cut(ea,la,ea.d):cut(ea,la,0),p[1]===1?ea.d-la:la);
    for(const q of chain.reverse()){const e=E[q[1]];add(e,q[2]===1?e.c:[...e.c].reverse(),e.d)}
    add(eb,end[1]===1?cut(eb,0,lb):cut(eb,eb.d,lb),end[1]===1?lb:eb.d-lb)}
  const via=[];for(const[n,,d]of parts){const N=routes.names[n];if(!N)continue;const l=via[via.length-1];if(l&&l[0]===N)l[1]+=d;else via.push([N,d])}
  return{m,h:best/1000,c:parts.flatMap(p=>p[1]),gapA:A.m,gapB:B.m,via:via.filter(v=>v[1]>60)};
}
window.path=path;
function clearRoute(){map.getSource('route')?.setData(fc());const r=$('#r');if(r)r.innerHTML=''}
function route(p,walk){
  if(!routes)return toast('Directions could not be loaded.');
  const o=$('#r');
  if(!me){locate();o.innerHTML='<p class="sub">Finding your location. Tap Drive or Walk again when the blue dot appears.</p>';return}
  if(!isle(me)){o.innerHTML='<p class="sub">Directions start from where you are, so they work once you are on Kauai.</p>';return}
  const r=path(me,[p[2],p[3]],walk);
  if(!r){o.innerHTML=`<p>No ${walk?'walking':'driving'} route found on the saved roads.</p>`;return}
  map.getSource('route').setData(fc({type:'Feature',properties:{},geometry:{type:'LineString',coordinates:r.c}}));
  const mins=Math.max(1,Math.round(r.h*60)),t=mins<60?mins+' min':Math.floor(mins/60)+' h '+mins%60+' min';
  o.innerHTML=`<p><b>${t}</b> · ${far(r.m)}${r.via.length?' via '+esc([...r.via].sort((a,b)=>b[1]-a[1])[0][0]):''}</p>${r.gapB>120?`<p class="sub">The mapped ${walk?'path':'road'} ends ${far(r.gapB)} from this spot.</p>`:''}<p class="sub">Estimate without traffic, closures or weather. Follow road signs.</p>${r.via.length>1?`<details><summary>Roads in order</summary>${r.via.map(v=>`<p>${esc(v[0])} <span class="sub">${far(v[1])}</span></p>`).join('')}</details>`:''}`;
  const b=new maplibregl.LngLatBounds();r.c.forEach(c=>b.extend(c));setFollow(false);
  map.fitBounds(b,{padding:{top:130,bottom:Math.min(innerHeight*.5,$('#card').offsetHeight+70),left:40,right:70},pitch:35,duration:1400,maxZoom:16.5});
}
boot();
