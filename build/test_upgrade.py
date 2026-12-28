import subprocess,time,shutil
from playwright.sync_api import sync_playwright
def serve():
    s=subprocess.Popen(['python3','-m','http.server','8124','-d','/tmp/w'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1);return s
srv=serve();U='http://localhost:8124/?browser'
with sync_playwright() as p:
    c=p.chromium.launch_persistent_context('/tmp/pu'+str(time.time()),executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'],viewport={'width':390,'height':844})
    def op():
        g=c.new_page();g.on('pageerror',lambda e:print('PE',e));g.goto(U);return g
    g=op();g.click('#go');g.wait_for_selector('#open',timeout=120000);g.close();print('v1 installed')
    shutil.rmtree('/tmp/w');shutil.copytree('/root/k/app','/tmp/w');srv.kill();srv.wait();srv=serve()
    g=op();g.wait_for_timeout(5000);print('caches',g.evaluate("(async()=>{const k=await caches.keys(),r=await navigator.serviceWorker.getRegistration();return [k,r.installing?.state,r.waiting?.state,r.active?.state]})()"));g.close()                      # background update lands
    srv.kill();srv.wait();c.set_offline(True)
    g=op();g.wait_for_function('window.ready===true',timeout=40000);print('offline mid-update: opens, photo detail',g.evaluate('[IDX.sz,typeof HD!=\'undefined\'&&!!HD,Object.keys(IDX.tiles).length]'));g.close()
    c.set_offline(False);srv=serve();g=op();g.wait_for_timeout(6000);print(g.evaluate("(async()=>[navigator.onLine,await caches.keys(),document.querySelector('#step').innerText,document.querySelector('#setup').hidden,typeof IDX=='undefined'?0:IDX?.sz])()"));g.close();srv.kill();srv.wait();c.set_offline(True);g=op();g.wait_for_function('window.ready===true',timeout=40000);print('NEW app, old pieces, offline: opens with detail',g.evaluate('[IDX.sz,typeof HD!=\'undefined\'&&!!HD,Object.keys(IDX.tiles).length]'));g.close();c.set_offline(False);srv=serve();g=op();g.wait_for_selector('#go');print(g.inner_text('#step')[:120]);g.click('#go');g.wait_for_selector('#open',timeout=120000)
    srv.kill();srv.wait();c.set_offline(True);g.close()
    g=op();g.wait_for_function('window.ready===true',timeout=40000);print('after update offline, photo detail',g.evaluate('[IDX.sz,typeof HD!=\'undefined\'&&!!HD,Object.keys(IDX.tiles).length]'));c.close()
