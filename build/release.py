import os,json,hashlib
os.chdir('app');F=['./'];H=hashlib.sha1()
for r,_,fs in os.walk('.'):
    for f in sorted(fs):
        p=os.path.relpath(os.path.join(r,f),'.')
        if p.startswith('d/') or p=='sw.js':continue
        H.update(p.encode()+open(p,'rb').read())
        if p!='index.html':F.append(p)
s=open('../src/sw.js').read().replace('__VERSION__',H.hexdigest()[:10]).replace('__FILES__',json.dumps(sorted(F)))
open('sw.js','w').write(s);print(len(F),H.hexdigest()[:10])
