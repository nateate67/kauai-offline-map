// VERSION is stamped by the build so a new release refreshes the app files.
const V='shell-28720ec573';
const FILES=["./", "app.css", "app.js", "fonts/Noto Sans Italic/0-255.pbf", "fonts/Noto Sans Italic/1024-1279.pbf", "fonts/Noto Sans Italic/256-511.pbf", "fonts/Noto Sans Italic/512-767.pbf", "fonts/Noto Sans Italic/768-1023.pbf", "fonts/Noto Sans Italic/7680-7935.pbf", "fonts/Noto Sans Italic/8192-8447.pbf", "fonts/Noto Sans Italic/9472-9727.pbf", "fonts/Noto Sans Medium/0-255.pbf", "fonts/Noto Sans Medium/1024-1279.pbf", "fonts/Noto Sans Medium/256-511.pbf", "fonts/Noto Sans Medium/512-767.pbf", "fonts/Noto Sans Medium/768-1023.pbf", "fonts/Noto Sans Medium/7680-7935.pbf", "fonts/Noto Sans Medium/8192-8447.pbf", "fonts/Noto Sans Medium/9472-9727.pbf", "fonts/Noto Sans Regular/0-255.pbf", "fonts/Noto Sans Regular/1024-1279.pbf", "fonts/Noto Sans Regular/256-511.pbf", "fonts/Noto Sans Regular/512-767.pbf", "fonts/Noto Sans Regular/768-1023.pbf", "fonts/Noto Sans Regular/7680-7935.pbf", "fonts/Noto Sans Regular/8192-8447.pbf", "fonts/Noto Sans Regular/9472-9727.pbf", "icon-180.png", "icon-192.png", "icon-512.png", "index-hd.json", "index-v1.json", "index-v2.json", "index.json", "manifest.webmanifest", "maplibre-LICENSE.txt", "maplibre-gl-csp-worker.js", "maplibre-gl-csp.js", "maplibre-gl.css", "mesh.js", "routes.json", "search.json", "trees.webp"];
self.addEventListener('install',e=>e.waitUntil((async()=>{
  const c=await caches.open(V);
  await Promise.all(FILES.map(async f=>{const r=await fetch(f,{cache:'reload'});if(!r.ok)throw Error(f+' '+r.status);await c.put(f,r)}));
  await self.skipWaiting();
})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{
  for(const k of await caches.keys())if(k.startsWith('shell-')&&k!==V)await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=='GET'||u.origin!==location.origin||u.pathname.includes('/d/'))return;
  e.respondWith((async()=>{
    const c=await caches.open(V);
    const hit=await c.match(e.request,{ignoreSearch:true})||(e.request.mode==='navigate'&&await c.match('./'));
    return hit||fetch(e.request);
  })());
});
