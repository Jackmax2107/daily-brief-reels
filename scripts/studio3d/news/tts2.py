import json,os,base64,urllib.request,urllib.error,numpy as np,soundfile as sf,sys
ks=[k.strip() for k in open(os.path.expanduser("~/.gemini_key")).read().replace("\n",",").split(",") if k.strip()][::-1]
L=dict(json.load(open('lines.json')));names=sys.argv[1].split(',')
txt="\n\n".join(L[n] for n in names)
p="Read this Hindi news script aloud in a warm, excited, dramatic reel-host style, with a clear two second silence between paragraphs:\n\n"+txt
for m in sys.argv[2].split(','):
    for i,k in enumerate(ks):
        b={"contents":[{"parts":[{"text":p}]}],"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":"Puck"}}}}}
        r=urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",data=json.dumps(b).encode(),headers={"Content-Type":"application/json","x-goog-api-key":k})
        try:
            d=json.load(urllib.request.urlopen(r,timeout=170));a=np.frombuffer(base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]),np.int16);sf.write('combo.wav',a,24000);print(m,'key',i,'ok',len(a)/24000)
            e=np.abs(a.astype(float));h=480;q=np.sqrt((e[:len(e)//h*h].reshape(-1,h)**2).mean(1));z=q<.05*np.percentile(q,95);j=0
            while j<len(z):
                if z[j]:
                    s=j
                    while j<len(z) and z[j]:j+=1
                    if j-s>=20:print(round(s*.02,2),round(j*.02,2),end=' | ')
                else:j+=1
            sys.exit()
        except urllib.error.HTTPError as x:
            s=x.read().decode();print(m,i,x.code,'day' if 'PerDay' in s else s[:120].replace('\n',' '))
        except SystemExit: raise
        except Exception as x: print(m,i,type(x).__name__)
