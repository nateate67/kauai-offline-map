from PIL import Image,ImageDraw
import numpy as np
D=np.load('data/dem14.npy')[::8,::8];h,w=D.shape;S=1024;k=S*.8/max(h,w)
im=Image.new('RGB',(S,S),'#0b3b46')
for lv,c in((0.5,'#f7dfa6'),(12,'#5fa66a'),(250,'#3f8757'),(700,'#2b6a4a'),(1150,'#c98a4e')):
    m=Image.fromarray(((D>lv)*255).astype('u1')).resize((int(w*k),int(h*k)),3).point(lambda v:255*(v>127));im.paste(Image.new('RGB',m.size,c),((S-m.width)//2,(S-m.height)//2),m)
for s in(180,192,512):im.resize((s,s),1).save(f'app/icon-{s}.png')
