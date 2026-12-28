from PIL import Image,ImageOps
import os
f=[x for x in ['a1','a0','a2','a3','a4','a5','a6','a7'] if os.path.exists(f'/tmp/{x}.png')]
im=Image.new('RGB',(4*390,2*844))
for i,x in enumerate(f):im.paste(Image.open(f'/tmp/{x}.png').resize((390,844)),(i%4*390,i//4*844))
im.save('/tmp/all.png')
