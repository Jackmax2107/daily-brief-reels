"""'X क्या है?' explainer reel — clean dark design, step boxes that build one by one, Hinglish.

python3 scripts/explainer.py WORKDIR stories/explainer.json [stills]
"""
import json, os, subprocess, sys, wave, io
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1080, 1920, 30, 24000
HF = os.path.join(HERE, "fonts", "Hind-700.ttf"); HF6 = os.path.join(HERE, "fonts", "Hind-600.ttf")
def hf(s, w=700): return ImageFont.truetype(HF if w == 700 else HF6, s, layout_engine=ImageFont.Layout.RAQM)
INTER = "/usr/share/fonts/opentype/inter/"
def inter(n, s): return ImageFont.truetype(INTER + n, s)
BG = (6, 12, 24); WHITE = (240, 244, 250); GREY = (140, 150, 170); ORANGE = (255, 140, 40)
COLS = {"blue": (56, 189, 248), "green": (74, 222, 128), "orange": (251, 146, 60), "pink": (244, 114, 182),
        "purple": (167, 139, 250), "yellow": (250, 204, 21)}

cfg = json.load(open(os.path.abspath(sys.argv[2])))
OUT = os.path.abspath(cfg["output"]); HANDLE = cfg.get("handle", "@thedailybrief.ayush")
work = sys.argv[1]; os.makedirs(work, exist_ok=True); os.chdir(work)
STILLS = len(sys.argv) > 3 and sys.argv[3] == "stills"

# ---------------- voice (Piper 'pratham') ----------------
from piper import PiperVoice, SynthesisConfig
from scipy.signal import resample_poly
PV = PiperVoice.load(os.environ.get("PIPER_HI", "/home/claude/hitts/vits-piper-hi_IN-pratham-medium/hi_IN-pratham-medium.onnx"),
                     config_path=os.environ.get("PIPER_HI", "/home/claude/hitts/vits-piper-hi_IN-pratham-medium/hi_IN-pratham-medium.onnx") + ".json")
import re as _re
def _tts1(text):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        # livelier delivery: a touch faster, more pitch/timing variation
        PV.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=0.9, noise_scale=0.85, noise_w_scale=1.0))
    buf.seek(0)
    with wave.open(buf, "rb") as wf:
        sr0 = wf.getframerate(); x = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    a = resample_poly(x, 160, 147).astype(np.float32) if sr0 == 22050 else x
    nz = np.where(np.abs(a) > 0.01)[0]
    return a[max(nz[0] - 150, 0): nz[-1] + 600]
def tts(text):
    """Speak sentence by sentence with a short pause after each (clear, energetic pacing)."""
    parts = [p_.strip() for p_ in _re.split(r"(?<=[।?!])\s+", text) if p_.strip()]
    out = []
    for k, p_ in enumerate(parts):
        out.append(_tts1(p_))
        if k < len(parts) - 1: out.append(np.zeros(int(0.32 * SR), np.float32))
    return np.concatenate(out)

# timeline of segments: (kind, payload, spoken)
segs = [("hook", None, cfg["hook"]["spoken"]), ("title", None, cfg["title_spoken"])]
for i, st in enumerate(cfg["steps"]):
    segs.append(("step", i, st["spoken"]))
if cfg.get("why"): segs.append(("why", None, cfg["why"]["spoken"]))   # optional (quick-news reels skip it)
if cfg.get("quiz"): segs.append(("quiz", None, cfg["quiz"]["spoken"]))
segs.append(("outro", None, cfg["outro"]["spoken"]))
audio = []; T = []; t = 0.3
for kind, p, sp in segs:
    a = tts(sp); pad = {"hook": 0.45, "title": 0.35, "step": 0.6, "why": 0.5, "quiz": 0.25, "outro": 0.3}[kind]
    extra = 6.0 if kind == "quiz" else (1.2 if kind == "outro" else 0)
    T.append(dict(kind=kind, p=p, start=t, voice=len(a) / SR, end=t + len(a) / SR + pad + extra))
    audio.append((t, a)); t = T[-1]["end"]
TOTAL = round(t * FPS) / FPS
voice = np.zeros(int(TOTAL * SR) + SR, np.float32)
for t0, a in audio:
    i0 = int(t0 * SR); voice[i0:i0 + len(a)] += a
print("total", round(TOTAL, 1))

# ---------------- sfx ----------------
rng = np.random.default_rng(3)
def pop(g=0.28):
    tt = np.arange(int(0.16 * SR)) / SR; return (np.sin(2 * np.pi * (700 + 900 * tt) * tt) * np.exp(-tt * 26) * g).astype(np.float32)
def whoosh(g=0.35):
    n = int(0.4 * SR); x = rng.standard_normal(n).astype(np.float32); y = np.zeros(n, np.float32); v = 0
    for k in range(n): a_ = 0.02 + 0.25 * k / n; v += a_ * (x[k] - v); y[k] = v
    return (y / (np.abs(y).max() + 1e-9) * np.sin(np.pi * np.arange(n) / n) ** 2 * g).astype(np.float32)
def tick(g=0.25):
    tt = np.arange(int(0.03 * SR)) / SR; return (rng.standard_normal(len(tt)) * np.exp(-tt * 300) * g).astype(np.float32)
def place(clip, at):
    i0 = int(at * SR); m = min(len(clip), len(voice) - i0)
    if m > 0: voice[i0:i0 + m] += clip[:m]
for s in T:
    if s["kind"] in ("title", "why", "quiz", "outro"): place(whoosh(), max(0, s["start"] - 0.2))
    if s["kind"] == "step": place(pop(), s["start"])
    if s["kind"] == "quiz":
        for k in range(len(cfg["quiz"]["options"])): place(pop(0.22), s["start"] + 0.6 + k * 0.35)
        for k in range(5): place(tick(), s["start"] + s["voice"] + 0.4 + k)
sf.write("voice_raw.wav", voice[:int(TOTAL * SR)], SR)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "voice_raw.wav", "-af",
                f"asetrate={int(SR * 1.035)},aresample={SR},atempo={1 / 1.035:.5f},highpass=f=80,"
                "equalizer=f=200:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1.2:g=3,acompressor=threshold=-20dB:ratio=3:attack=5:release=80",
                "-ar", str(SR), "voice.wav"], check=True)

# ---------------- drawing helpers ----------------
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def lay(text, fnt, width, lh):
    out, x, y = [], 0, 0
    for w in text.split():
        wl = fnt.getlength(w)
        if x > 0 and x + wl > width: x, y = 0, y + lh
        out.append((w, x, y)); x += wl + fnt.getlength(" ")
    return out, y + lh
def centered(d, text_lines, fnt, y, fill, lh):
    rows = {}
    for w, x, yy in text_lines: rows.setdefault(yy, []).append(w)
    for yy, ws in rows.items():
        s = " ".join(ws); d.text(((W - fnt.getlength(s)) / 2, y + yy), s, font=fnt, fill=fill)

def make_bg():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    g = Image.new("L", (W // 4, H // 4), 0); gd = ImageDraw.Draw(g)
    gd.ellipse([40, 60, 230, 250], fill=40); gd.ellipse([-60, 320, 120, 500], fill=30)
    glow = g.filter(ImageFilter.GaussianBlur(30)).resize((W, H))
    im.paste(Image.new("RGB", (W, H), (30, 60, 120)), (0, 0), glow)
    for x in range(40, W, 54):
        for y in range(40, H, 54): d.point((x, y), fill=(22, 32, 52))
    return im
BGIM = make_bg()
f_series = inter("Inter-Bold.otf", 26); f_title = hf(64); f_box = hf(50); f_sub = hf(36, 600)
f_hook = inter("InterDisplay-Black.otf", 230); f_full = hf(70); f_small = hf(34, 600)

def header(d, a=255):
    s = cfg.get("series", "CURRENT AFFAIRS  |  EXPLAINED")
    sp = 6; tw = sum(f_series.getlength(c) + sp for c in s) - sp; x = (W - tw) / 2
    for c in s:
        d.text((x, 250), c, font=f_series, fill=GREY + (a,)); x += f_series.getlength(c) + sp
    d.rectangle([W / 2 - 34, 296, W / 2 + 34, 301], fill=ORANGE + (a,))
    d.text((60, 1590), HANDLE, font=f_small, fill=(110, 120, 145, a))
    dt = cfg.get("date_label", ""); d.text((W - 60 - f_small.getlength(dt), 1590), dt, font=f_small, fill=(110, 120, 145, a))

def seg_at(t):
    for s in T:
        if s["start"] - 0.25 <= t < s["end"]: return s
    return T[-1]

steps = cfg["steps"]; NS = len(steps)
BOX_W = 820; BOX_X = (W - BOX_W) // 2
# fit up to ~6 steps (weekly recap): tighten gaps/line height until the stack ends above the date line
for GAP, SLH, BOXW in ((58, 46, 820), (40, 42, 880), (28, 40, 920)):
    BOX_W = BOXW; BOX_X = (W - BOX_W) // 2
    step_rects = []; y = 470
    for st in steps:
        sl, sh = lay(st["sub"], f_sub, BOX_W - 60, SLH)
        h = 70 + sh + 30
        step_rects.append((y, h, sl)); y += h + GAP
    if y - GAP + 60 <= 1570: break

def frame(i):
    t = i / FPS
    im = BGIM.copy(); d = ImageDraw.Draw(im, "RGBA")
    s = seg_at(t); k = s["kind"]
    # gentle drift of particles
    for j in range(24):
        px = (j * 97 + t * 12 * (1 + j % 3)) % W; py = (j * 173 - t * 18 * (1 + j % 2)) % H
        d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(80, 110, 170, 90))
    if k == "hook":
        tt = t - s["start"]; e = ease(tt / 0.35); sc = 1.5 - 0.5 * e
        f = inter("InterDisplay-Black.otf", int(230 * sc)); word = cfg["hook"]["word"]
        d.text(((W - f.getlength(word)) / 2, 700 - (sc - 1) * 120), word, font=f, fill=ORANGE + (int(255 * e),))
        full = cfg["hook"]["full"]; n = int(len(full) * max(0, min(1, (tt - 0.4) / 1.4)))
        part = full[:n] + ("|" if (n < len(full) and int(t * 4) % 2 == 0) else "")
        d.text(((W - f_full.getlength(full)) / 2, 990), part, font=f_full, fill=WHITE)
        header(d)
    elif k in ("title", "step"):
        header(d)
        tl, th = lay(cfg["title"], f_title, 900, 80)
        te = ease((t - T[1]["start"] + 0.25) / 0.4)
        centered(d, tl, f_title, 340 + int(20 * (1 - te)), WHITE + (int(255 * te),), 80)
        for j, st in enumerate(steps):
            sj = next(x for x in T if x["kind"] == "step" and x["p"] == j)
            e = ease((t - sj["start"]) / 0.35)
            if e <= 0: continue
            y0, h, sl = step_rects[j]; y0 = y0 + 60 + int(30 * (1 - e))
            col = COLS.get(st.get("color", "blue"), COLS["blue"])
            active = sj["start"] <= t < sj["end"]
            glow = int(70 + 50 * np.sin(t * 5)) if active else 30
            d.rounded_rectangle([BOX_X - 6, y0 - 6, BOX_X + BOX_W + 6, y0 + h + 6], radius=26, outline=col + (int(glow * e),), width=6)
            d.rounded_rectangle([BOX_X, y0, BOX_X + BOX_W, y0 + h], radius=22, fill=(16, 22, 48, int(255 * e)), outline=col + (int(255 * e),), width=3)
            d.text(((W - f_box.getlength(st["head"])) / 2, y0 + 16), st["head"], font=f_box, fill=col + (int(255 * e),))
            centered(d, sl, f_sub, y0 + 76, (215, 222, 235, int(255 * e)), SLH)
            if j < NS - 1:
                ay = y0 + h + max(6, GAP // 2 - 9); ae = ease((t - sj["start"] - 0.25) / 0.3)
                if ae > 0:
                    d.polygon([(W / 2 - 13, ay), (W / 2 + 13, ay), (W / 2, ay + 18)], fill=ORANGE + (int(255 * ae),))
    elif k == "why":
        header(d); tt = t - s["start"]; e = ease(tt / 0.35)
        w = cfg["why"]; f_t = hf(64)
        d.text(((W - f_t.getlength(w["title"])) / 2, 360), w["title"], font=f_t, fill=WHITE + (int(255 * e),))
        y = 500
        for j, ptxt in enumerate(w["points"]):
            pe = ease((tt - 0.4 - j * 0.9) / 0.35)
            if pe <= 0: y += 150; continue
            pl, ph = lay(ptxt, f_sub, 720, 48)
            col = list(COLS.values())[j % len(COLS)]
            d.rounded_rectangle([BOX_X + int(40 * (1 - pe)), y, BOX_X + BOX_W, y + ph + 50], radius=20, fill=(16, 22, 48, int(255 * pe)))
            d.rectangle([BOX_X + int(40 * (1 - pe)), y + 10, BOX_X + 8 + int(40 * (1 - pe)), y + ph + 40], fill=col + (int(255 * pe),))
            for ww, wx, wy in pl:
                d.text((BOX_X + 50 + wx, y + 22 + wy), ww, font=f_sub, fill=(225, 230, 242, int(255 * pe)))
            y += ph + 80
    elif k == "quiz":
        header(d); tt = t - s["start"]; e = ease(tt / 0.3); q = cfg["quiz"]
        f_q = hf(68); ttl = "आज का सवाल"
        d.text(((W - f_q.getlength(ttl)) / 2, 340), ttl, font=f_q, fill=ORANGE + (int(255 * e),))
        ql, qh = lay(q["q"], hf(46), 880, 62)
        for ww, wx, wy in ql: d.text((100 + wx, 460 + wy), ww, font=hf(46), fill=WHITE)
        oy = 460 + qh + 40
        for j, op in enumerate(q["options"]):
            pe = ease((tt - 0.6 - j * 0.35) / 0.2)
            if pe <= 0: continue
            yy = oy + j * 118; col = list(COLS.values())[j]
            d.rounded_rectangle([BOX_X, yy, BOX_X + BOX_W, yy + 94], radius=47, fill=(16, 22, 48, int(255 * pe)), outline=col + (int(255 * pe),), width=3)
            d.ellipse([BOX_X + 14, yy + 13, BOX_X + 82, yy + 81], fill=col + (int(255 * pe),))
            lab = "ABCD"[j]; fl = inter("InterDisplay-Black.otf", 42)
            d.text((BOX_X + 48 - fl.getlength(lab) / 2, yy + 19), lab, font=fl, fill=BG)
            d.text((BOX_X + 110, yy + 18), op, font=hf(44), fill=WHITE + (int(255 * pe),))
        cd = tt - (s["voice"] + 0.4)
        if cd >= 0:
            left = max(0, 5 - int(cd)); frac = 1 - (cd % 1.0) if left > 0 else 0
            cy = oy + len(q["options"]) * 118 + 80
            d.ellipse([W / 2 - 64, cy - 64, W / 2 + 64, cy + 64], outline=(50, 60, 95), width=10)
            d.arc([W / 2 - 64, cy - 64, W / 2 + 64, cy + 64], -90, -90 + 360 * frac, fill=ORANGE, width=10)
            fc = inter("InterDisplay-Black.otf", 66); d.text((W / 2 - fc.getlength(str(left)) / 2, cy - 42), str(left), font=fc, fill=WHITE)
            cta = "जवाब कमेंट में दें"; fc2 = hf(44); cw = fc2.getlength(cta) + 100
            d.rounded_rectangle([W / 2 - cw / 2, cy + 100, W / 2 + cw / 2, cy + 186], radius=43, fill=WHITE)
            d.text((W / 2 - cw / 2 + 40, cy + 112), cta, font=fc2, fill=BG)
            ax = W / 2 + cw / 2 - 48; ay = cy + 136 + 5 * np.sin(t * 8)
            d.polygon([(ax - 14, ay), (ax + 14, ay), (ax, ay + 20)], fill=ORANGE)
    else:  # outro
        tt = t - s["start"]; e = ease(tt / 0.4); o = cfg["outro"]
        fb = inter("InterDisplay-Black.otf", 92)
        for j, c in enumerate([ORANGE, WHITE, (19, 136, 8)]):
            d.rectangle([W / 2 - 150 + j * 104, 650, W / 2 - 60 + j * 104, 662], fill=c + (int(255 * e),))
        d.text(((W - fb.getlength("THE DAILY BRIEF")) / 2, 700), "THE DAILY BRIEF", font=fb, fill=WHITE + (int(255 * e),))
        ol, _ = lay(o["line"], hf(46), 900, 60)
        centered(d, ol, hf(46), 850, (200, 210, 230, int(255 * e)), 60)
        fl = f"Follow {HANDLE}"; fw = hf(46).getlength(fl) + 80
        d.rounded_rectangle([W / 2 - fw / 2, 1010, W / 2 + fw / 2, 1100], radius=45, fill=ORANGE + (int(255 * e),))
        d.text((W / 2 - fw / 2 + 40, 1024), fl, font=hf(46), fill=BG + (int(255 * e),))
        if TOTAL - t < 0.6:
            d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * (1 - (TOTAL - t) / 0.6))))
    return im

n = int(TOTAL * FPS)
if STILLS:
    for s in T:
        tt = min(s["end"] - 0.1, s["start"] + s["voice"] + 0.1)
        frame(int(tt * FPS)).save(f"still_{s['kind']}_{s['p']}.png")
    sys.exit()
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                      "-i", "-", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", "video.mp4"], stdin=subprocess.PIPE)
for i in range(n): p.stdin.write(frame(i).tobytes())
p.stdin.close(); p.wait()
subprocess.run(["python3", os.path.join(HERE, "music.py"), str(TOTAL + 0.5), "music.wav"], check=True)
subprocess.run('ffmpeg -y -loglevel error -i voice.wav -i music.wav -filter_complex '
               '"[0:a]aresample=44100,volume=1.5,asplit=2[v][sc];[1:a]volume=0.22[m];'
               '[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];'
               '[v][md]amix=inputs=2:duration=first:normalize=0,afade=t=out:st=%.2f:d=0.8,alimiter=limit=0.95[a]" '
               '-map "[a]" -c:a pcm_s16le mixed.wav' % (TOTAL - 0.8), shell=True, check=True)
subprocess.run('ffmpeg -y -loglevel error -i video.mp4 -i mixed.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest '
               '-movflags +faststart final.mp4', shell=True, check=True)
os.makedirs(os.path.dirname(OUT), exist_ok=True); os.replace("final.mp4", OUT)
print("done", OUT, round(TOTAL, 1))
