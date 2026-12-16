import sys, json, numpy as np, soundfile as sf
sr = 44100
dur = float(sys.argv[1])
N = int(dur * sr); t = np.arange(N) / sr
bpm = 122; beat = 60 / bpm; bar = 4 * beat
rng = np.random.default_rng(1)

def note(m): return 440 * 2 ** ((m - 69) / 12)
# Am - F - C - G
chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]
bass = [45, 41, 48, 43]
mix = np.zeros(N)

# soft pad
for i, ch in enumerate(chords * 50):
    s = int(i * bar * sr); e = min(N, int((i + 1) * bar * sr) + int(0.3 * sr))
    if s >= N: break
    tt = np.arange(e - s) / sr
    env = np.minimum(1, tt / 0.4) * np.minimum(1, (bar + 0.3 - tt) / 0.5).clip(0)
    for m in ch:
        f = note(m + 12)
        mix[s:e] += 0.05 * env * (np.sin(2*np.pi*f*tt) + 0.3*np.sin(2*np.pi*2*f*tt + 0.3)) * (1 + 0.1*np.sin(2*np.pi*0.3*tt))
    f = note(bass[i % 4])
    for b in range(4):
        bs = s + int(b * beat * sr); be = min(N, bs + int(beat * sr * 0.9))
        if bs >= N: break
        bt = np.arange(be - bs) / sr
        mix[bs:be] += 0.12 * np.exp(-bt * 3) * np.sin(2*np.pi*f*bt)

# arpeggio plucks (8ths)
k = 0
while True:
    s = int(k * beat / 2 * sr)
    if s >= N: break
    ch = chords[int(k // 8) % 4]
    m = ch[[0, 1, 2, 1][k % 4]] + 24
    e = min(N, s + int(0.35 * sr)); tt = np.arange(e - s) / sr
    mix[s:e] += 0.045 * np.exp(-tt * 9) * np.sign(np.sin(2*np.pi*note(m)*tt)) * 0.5 + 0.03*np.exp(-tt*9)*np.sin(2*np.pi*note(m)*tt)
    k += 1

# kick on beats, hat on off-beats
k = 0
while True:
    s = int(k * beat * sr)
    if s >= N: break
    e = min(N, s + int(0.25 * sr)); tt = np.arange(e - s) / sr
    mix[s:e] += 0.22 * np.exp(-tt * 18) * np.sin(2*np.pi*(50 + 90*np.exp(-tt*30))*tt)
    if k % 2 == 1:  # clap on 2 and 4
        ce = min(N, s + int(0.12 * sr)); cl = ce - s
        mix[s:ce] += 0.10 * rng.standard_normal(cl) * np.exp(-np.arange(cl) / sr * 30)
    hs = s + int(beat / 2 * sr); he = min(N, hs + int(0.05 * sr))
    if hs < N:
        mix[hs:he] += 0.05 * rng.standard_normal(he - hs) * np.exp(-np.arange(he - hs) / sr * 80)
    k += 1

# smooth highs a little, normalise, fades
mix = np.convolve(mix, np.ones(4) / 4, mode="same")
mix /= np.abs(mix).max() + 1e-9
fade = np.ones(N); fi, fo = int(0.8 * sr), int(2.0 * sr)
fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
sf.write(sys.argv[2], (mix * fade * 0.8).astype(np.float32), sr)
print(round(dur, 2))
