import json,numpy as np,soundfile as sf,subprocess
SR=44100;TL=json.load(open('timeline.json'));tot=TL[-1]['end'];N=int(tot*SR)+SR
S={s['id']:s for s in TL};rng=np.random.default_rng(4);fx=np.zeros((N,2));vo=np.zeros(N)
def put(a,t,g=1,pan=0):
    i=int(t*SR);a=a[:max(0,N-i)]*g
    if i<0:a=a[-i:];i=0
    fx[i:i+len(a),0]+=a*(1-max(0,pan));fx[i:i+len(a),1]+=a*(1+min(0,pan))
T=lambda d:np.arange(int(d*SR))/SR
def lp(x,k):
    y=np.convolve(x,np.ones(k)/k,'same');return np.convolve(y,np.ones(k)/k,'same')
def thud(d=.7,f=52):
    t=T(d);ph=2*np.pi*(f*t+38*(1-np.exp(-t*28))/28*1.8);b=np.sin(ph)*np.exp(-t*7);n=lp(rng.standard_normal(len(t)),9)*np.exp(-t*30)*2.2;m=sum(np.sin(2*np.pi*q*t)*np.exp(-t*z)for q,z in((311,16),(478,20),(733,26)))*.10;return b+n+m
def whoosh(d=.5):
    t=T(d);n=rng.standard_normal(len(t));o=np.zeros(len(t))
    for k,(c) in enumerate((60,24,9,4)):o+=lp(n,c)*np.exp(-((t/d-(.25+.17*k))/.16)**2)*np.sqrt(c)
    return o/np.abs(o).max()
def click(f=1900):
    t=T(.09);return (np.sin(2*np.pi*f*t)*np.exp(-t*70)+rng.standard_normal(len(t))*np.exp(-t*160)*.5)
def tick(f=1250):
    t=T(.08);return np.sin(2*np.pi*f*t)*np.exp(-t*60)
def bell(b=880,d=1.6):
    t=T(d);return sum(a*np.sin(2*np.pi*b*r*t)*np.exp(-t*z) for r,a,z in((1,1,3),(1.5,.6,3.5),(2,.5,4.5),(3.01,.25,7)))/2
def riser(d):
    t=T(d);f=180*2**(2.2*t/d);return (np.sin(2*np.pi*np.cumsum(f)/SR)*.35+lp(rng.standard_normal(len(t)),6)*.9)*(t/d)**2.2
B=lambda n:S[n]['start']
def shat():
    t=T(.35);return rng.standard_normal(len(t))*np.exp(-t*24)*.5+sum(np.sin(2*np.pi*q*t)*np.exp(-t*30) for q in (620,1130,1710))*.3
for s in TL[1:]:put(whoosh(),s['start']-.27,.32)
h=B('hook')
for t in (.34,2.25):put(whoosh(.3),h+t-.28,.25) if t>1 else None;put(thud(.7,60),h+t,.85);put(click(500),h+t,.35)
for i in range(11):put(whoosh(.22),h+3.15+i*.13,.12);put(click(600+40*i),h+3.45+i*.13,.12)
put(riser(1.1),h+4.55,.2);put(thud(.6),h+5.65,.6)
b=B('brand');put(bell(660),b+.2,.16)
a=B('ans');put(bell(990),a+1.6,.18)
e=B('health')
for i in range(8):put(tick(900+60*i),e+.05+i*.07,.12)
for i in range(9):put(tick(520-14*i),e+1.75+.09*i,.34)
g=B('gst')
for i in range(3):put(thud(.35,80),g+.2+i*.12,.3)
put(click(1500),g+.88,.4);put(click(1700),g+3.2,.75);put(shat(),g+3.22,.3);put(bell(880),g+3.6,.16)
c=B('cup');put(whoosh(.4),c+1.45,.35);put(shat(),c+1.85,.8);put(thud(.4,90),c+1.85,.35);put(thud(.6),c+3.6,.6)
for i,f in enumerate((523,659,784,1046)):put(bell(f,1.3),c+3.65+i*.11,.17)
u=B('un');put(thud(.4,70),u+.15,.35);put(bell(440),u+1.05,.14);put(whoosh(.4),u+3.55,.3);put(click(900),u+4.03,.4);put(bell(784),u+4.05,.14)
z=B('gift');put(thud(.4,75),z+.18,.4);put(riser(.8),z+1.4,.16);put(thud(.5,65),z+2.2,.5);put(whoosh(.9),z+2.2,.5)
for i in range(2):put(click(1100),z+2.75+i*.15,.25)
put(bell(988),z+4.05,.18)
k=B('chip');put(whoosh(.7),k+.05,.25);put(thud(.6,58),k+2.55,.7);put(click(400),k+2.55,.5)
for i in range(3):put(click(700+150*i),k+4.75+i*.14,.3)
put(bell(784),k+5.05,.15)
q=B('quiz')
for t in (.45,.58,.2,.32):put(click(900),q+t+.34,.2)
for i in range(3):put(tick(),q+2.75+i,.38)
e=B('end');put(click(1300),e+.55,.6);put(bell(1174),e+.6,.15)
for i in range(12):put(tick(2400),e+.95+1.4*(i/12),.09)
put(bell(784,2),e+2.4,.18)
for i,s in enumerate(TL):
    x,sr=sf.read(f"v_{s['id']}.wav");n=int(len(x)*SR/sr);x=np.interp(np.arange(n)*sr/SR,np.arange(len(x)),x);x=x/np.percentile(np.abs(x),99.5)*.62
    k=int(s['voice']*SR);vo[k:k+n]+=x
sf.write('fx.wav',np.clip(fx,-1.5,1.5)[:int(tot*SR)]*.6,SR);sf.write('vo.wav',vo[:int(tot*SR)],SR)
subprocess.run(['python3','/home/claude/daily-brief-reels/scripts/music.py',str(tot+.5),'music.wav'],check=True)
subprocess.run(['ffmpeg','-y','-v','error','-i','vo.wav','-i','music.wav','-i','fx.wav','-filter_complex',
 '[0:a]highpass=f=75,acompressor=threshold=-20dB:ratio=2.8:attack=5:release=90,equalizer=f=3200:t=q:w=1:g=2,aresample=44100,asplit=2[v][k];[1:a]volume=.24[m];[m][k]sidechaincompress=threshold=.03:ratio=6:attack=20:release=300[md];[2:a]volume=1.0[f];[v][md][f]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.2:LRA=9,aresample=44100,afade=t=out:st=%.2f:d=0.6[a]'%(tot-.6),'-map','[a]','mix.wav'],check=True)
