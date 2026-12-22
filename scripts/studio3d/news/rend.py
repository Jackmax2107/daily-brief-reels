import sys,json,base64,subprocess,time,os
from playwright.sync_api import sync_playwright as P
from stills_args import ARGS
TL=json.load(open('timeline.json'));ids=sys.argv[1].split(',')
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=ARGS);g=b.new_page(viewport={'width':1080,'height':1920})
    g.on('pageerror',lambda m:print('ERR',m,flush=True))
    g.goto('http://127.0.0.1:8766/reel.html');g.wait_for_function('window.ready',timeout=120000)
    for s in TL:
        if s['id'] not in ids: continue
        a,e=round(s['start']*30),round(s['end']*30);q=time.time();o=f"seg_{s['id']}.mp4"
        f=subprocess.Popen(['ffmpeg','-y','-v','error','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','-','-vf','format=yuv420p','-c:v','libx264','-crf','17','-preset','veryfast','-r','30','-video_track_timescale','15360','tmp_'+o],stdin=subprocess.PIPE)
        for n in range(a,e):
            f.stdin.write(base64.b64decode(g.evaluate('n=>frame(n)',n).split(',')[1]))
            if (n-a)%60==0: print(s['id'],n-a,e-a,round(time.time()-q),flush=True)
        f.stdin.close();assert f.wait()==0;os.replace('tmp_'+o,o);print('done',s['id'],e-a,round(time.time()-q),flush=True)
