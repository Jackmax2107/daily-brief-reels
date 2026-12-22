import sys,json,base64,time
from playwright.sync_api import sync_playwright as P
from PIL import Image
import io
ARGS=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--no-sandbox','--disable-background-networking','--no-first-run']
ts=[a.split('@') for a in sys.argv[2:]];TL={s['id']:s for s in json.load(open('timeline.json'))}
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=ARGS);g=b.new_page(viewport={'width':1080,'height':1920})
    g.on('pageerror',lambda m:print('ERR',m));g.on('console',lambda m:m.type=='error' and print(m.text[:400]))
    g.goto('http://127.0.0.1:8766/reel.html');g.wait_for_function('window.ready',timeout=90000)
    ims=[]
    for a,t in ts:
        q=time.time();u=g.evaluate('t=>shot(t)',TL[a]['start']+float(t));ims.append(Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))));print(a,t,round(time.time()-q,2))
n=len(ims);c=min(n,5);w,h=(432,768) if n<=5 else (360,640);o=Image.new('RGB',(w*c,h*((n+c-1)//c)))
for i,m in enumerate(ims):o.paste(m.resize((w,h),1),(i%c*w,i//c*h))
o.save(sys.argv[1],quality=90)
