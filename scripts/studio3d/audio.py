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
h=S['hook']['start']
for t in (.06,1.17,1.87):put(thud(),h+t,.62)
for t in (6.05,6.75):put(whoosh(.35),h+t-.1,.22);put(click(700),h+t+.25,.25)
for s in TL[1:]:put(whoosh(),s['start']-.27,.34)
b=S['brand']['start'];put(bell(660),b+.25,.16)
a=S['ans']['start'];put(thud(.5,64),a+.35,.32);put(bell(990),a+1.5,.15)
d=S['deals']['start']
for q in (0,2.0,3.2):put(thud(.4,70),d+q+.26,.34)
for q in (1.75,2.95):put(whoosh(.5),d+q,.3)
put(bell(1100),d+3.5,.15)
l=S['lock']['start'];put(click(1500),l+.93,.7);put(thud(.4,80),l+.93,.4)
for i in range(3):put(tick([1000,1000,1000][i]),l+2+i,.4)
put(riser(3.0),l+2.05,.26)
r=S['reveal']['start'];put(thud(1.0,44),r+1.02,.75);put(bell(784,2.2),r+1.05,.22);put(thud(.6),r+1.6,.5)
g=S['gain']['start']
for i,q in enumerate((1.2,1.8,2.45,3.05)):put(thud(.3,90),g+q+.32,.26);put(tick(700+150*i),g+q+.32,.2)
z=S['quiz']['start']
for q in (.55,.68,.3,.42):put(click(900),z+q+.34,.22)
for i in range(3):put(tick(),z+3+i,.38)
put(bell(880),z+6,.13)
e=S['end']['start'];put(click(1300),e+.86,.6);put(bell(1174),e+.9,.16)
for i in range(12):put(tick(2400),e+1.0+1.5*(i/12),.10)
put(bell(784,2),e+2.5,.18)
for i,s in enumerate(TL):
    x,sr=sf.read(f'v{i}.wav');n=int(len(x)*SR/sr);x=np.interp(np.arange(n)*sr/SR,np.arange(len(x)),x);x=x/np.percentile(np.abs(x),99.5)*.62
    k=int(s['voice']*SR);vo[k:k+n]+=x
sf.write('fx.wav',np.clip(fx,-1.5,1.5)[:int(tot*SR)]*.6,SR);sf.write('vo.wav',vo[:int(tot*SR)],SR)
subprocess.run(['python3','/home/claude/daily-brief-reels/scripts/music.py',str(tot+.5),'music.wav'],check=True)
subprocess.run(['ffmpeg','-y','-v','error','-i','vo.wav','-i','music.wav','-i','fx.wav','-filter_complex',
 '[0:a]highpass=f=75,acompressor=threshold=-20dB:ratio=2.8:attack=5:release=90,equalizer=f=3200:t=q:w=1:g=2,aresample=44100,asplit=2[v][k];[1:a]volume=.24[m];[m][k]sidechaincompress=threshold=.03:ratio=6:attack=20:release=300[md];[2:a]volume=1.0[f];[v][md][f]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.2:LRA=9,aresample=44100,afade=t=out:st=%.2f:d=0.6[a]'%(tot-.6),'-map','[a]','mix.wav'],check=True)
