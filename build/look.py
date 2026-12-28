import subprocess,time,sys,json
from playwright.sync_api import sync_playwright
V={'han':[-159.4995,22.2065,16.6,62,20],'han2':[-159.4995,22.2065,18.2,60,-60],'kap':[-159.319,22.0765,17.2,62,-30],'poi':[-159.4575,21.8755,17,64,0],'poi2':[-159.4575,21.8775,15.6,66,-20],'can':[-159.655,22.062,14,70,60],'nap':[-159.64,22.17,13.6,72,140],'lih':[-159.349,21.955,17,60,40],'pri':[-159.48,22.218,16.6,62,0]}
names=sys.argv[1].split(',');port=8130
srv=subprocess.Popen(['python3','-m','http.server',str(port),'-d','app'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    c=b.new_context(viewport={'width':390,'height':700},device_scale_factor=2);g=c.new_page()
    g.on('console',lambda m:print('C',m.text[:300]) if m.type in('error','warning') and 'GPU stall' not in m.text else 0);g.on('pageerror',lambda e:print('PE',e))
    g.goto(f'http://localhost:{port}/?browser');g.click('#go',timeout=60000);g.wait_for_selector('#open',timeout=120000);g.click('#open');g.wait_for_function('window.ready===true',timeout=60000)
    for n in names:
        a=V[n];g.evaluate(f"map.jumpTo({{center:[{a[0]},{a[1]}],zoom:{a[2]},pitch:{a[3]},bearing:{a[4]}}})");g.wait_for_timeout(1500);t=time.time()
        try:g.wait_for_function('map.areTilesLoaded()&&mesh.ready',timeout=45000)
        except Exception:print('timeout',n,g.evaluate('[map.areTilesLoaded(),mesh.ready,mesh.t.size,mesh.busy]'))
        g.wait_for_timeout(1500);g.screenshot(path=f'/tmp/v_{n}.png',timeout=60000);print(n,round(time.time()-t,1),g.evaluate("[...mesh.t.values()].map(e=>[e.ok,e.empty,e.nb,e.nt].join())"))
finally:srv.kill()
from PIL import Image
im=Image.new('RGB',(780*min(3,len(names)),1400*((len(names)+2)//3)))
for i,n in enumerate(names):im.paste(Image.open(f'/tmp/v_{n}.png'),(i%3*780,i//3*1400))
im.thumbnail((2000,2400));im.save('/tmp/v.png')
