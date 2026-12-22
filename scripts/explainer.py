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

# ---------------- voice ----------------
# Default: Gemini TTS "Puck" with a native Hindi accent (needs an API key in $GEMINI_API_KEY or ~/.gemini_key).
# Fallback / cfg "voice": "pratham" -> local Piper Hindi voice.
import re as _re, hashlib, base64, time, urllib.request, urllib.error
def _gem_keys():
    raw = os.environ.get("GEMINI_API_KEY", "") + "," + os.environ.get("GEMINI_API_KEYS", "")
    kf = os.path.expanduser("~/.gemini_key")
    if os.path.exists(kf): raw += "," + open(kf).read()
    ks = [k.strip() for k in raw.replace("\n", ",").split(",") if k.strip()]
    return list(dict.fromkeys(ks))
GKEYS = _gem_keys(); GKEY = GKEYS[0] if GKEYS else ""
VOICE = cfg.get("voice", "gemini" if GKEY else "pratham")
GEM_MODEL = cfg.get("gemini_model", "gemini-3.8-flash-tts"); GEM_VOICE = cfg.get("gemini_voice", "Puck")
GEM_STYLE = ("Read the Hindi transcript below aloud and speak ONLY the transcript, nothing else. "
             "Voice: a young, cheerful, energetic Indian news presenter with a native Hindi accent, like a young man from Delhi; "
             "no foreign or English accent; Hindi pronunciation for every word. Leave a short pause after each sentence, "
             "and a LONG pause of about two seconds at every blank line between paragraphs.\n\nTRANSCRIPT:\n")
GEM_MODELS = [GEM_MODEL] + [m for m in ("gemini-3.1-flash-tts-preview", "gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts") if m != GEM_MODEL]
def _trim(a):
    nz = np.where(np.abs(a) > 0.01)[0]
    return a[max(nz[0] - 150, 0): nz[-1] + 600] if len(nz) else a
def _gemini_call(model, text, key=None):
    body = {"contents": [{"parts": [{"text": GEM_STYLE + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"languageCode": "hi-IN",
                                 "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEM_VOICE}}}}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key or GKEY})
    d = json.load(urllib.request.urlopen(req, timeout=300))
    pcm = base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768          # 24 kHz mono
def _split_on_pauses(a, texts):
    """Cut one long take into len(texts) parts. Candidate cuts = pauses; pick, in order, the pause nearest to where each
    section is expected to end (from its share of the script's characters), preferring longer pauses (dynamic programming)."""
    n = len(texts); hop = int(0.02 * SR)
    if n == 1: return [_trim(a)]
    env = np.sqrt(np.convolve((a[: len(a) // hop * hop].reshape(-1, hop) ** 2).mean(1), np.ones(3) / 3, "same"))
    quiet = env < max(0.006, 0.06 * np.percentile(env, 95))
    cands = []; i = 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]: j += 1
            if i > 0 and j < len(quiet) and (j - i) * 0.02 >= 0.2: cands.append(((i + j) / 2 * 0.02, (j - i) * 0.02))
            i = j
        else: i += 1
    if len(cands) < n - 1: return None
    total = len(a) / SR; w = np.array([len(t) + 12 for t in texts], float)       # +12: fixed per-section overhead
    exp = np.cumsum(w)[:-1] / w.sum() * total
    m = len(cands); INF = 1e18
    cost = [[INF] * m for _ in range(n - 1)]; back = [[-1] * m for _ in range(n - 1)]
    def c(k, j): t, L = cands[j]; return (t - exp[k]) ** 2 - 1.5 * min(L, 1.5)
    for j in range(m): cost[0][j] = c(0, j)
    for k in range(1, n - 1):
        best, bj = INF, -1
        for j in range(m):
            if j > 0 and cost[k - 1][j - 1] < best: best, bj = cost[k - 1][j - 1], j - 1
            if bj >= 0: cost[k][j] = best + c(k, j); back[k][j] = bj
    j = int(np.argmin(cost[n - 2])); picks = [j]
    for k in range(n - 2, 0, -1): j = back[k][j]; picks.append(j)
    picks = picks[::-1]
    bounds = [0] + [int(cands[j][0] * SR) for j in picks] + [len(a)]
    parts = [_trim(a[bounds[k]: bounds[k + 1]]) for k in range(n)]
    for k in range(n - 1):                                   # sanity: no cut wildly off its expected place
        if abs(cands[picks[k]][0] - exp[k]) > 4.0: return None
    return parts
def gemini_segments(texts):
    """One request per section -> exact sync. Same model for the whole reel; keys rotate when one hits its quota."""
    os.makedirs("tts_cache", exist_ok=True)
    dead = set()                                             # (model, key) pairs out of quota
    for model in GEM_MODELS:
        parts = []
        for text in texts:
            cp = os.path.join("tts_cache", "seg_" + hashlib.sha1(f"{model}|{GEM_VOICE}|{text}".encode()).hexdigest() + ".npy")
            if os.path.exists(cp): parts.append(np.load(cp)); continue
            got = None
            for key in GKEYS:
                if (model, key) in dead: continue
                for attempt in range(5):
                    try:
                        got = _trim(_gemini_call(model, text, key)); break
                    except urllib.error.HTTPError as e:
                        body = e.read()
                        if e.code == 429 and b"PerDay" in body:
                            dead.add((model, key)); print("gemini", model, "key daily quota used up", flush=True); break
                        if e.code in (429, 500, 502, 503, 504):            # per-minute limit / server busy -> wait
                            print("gemini", model, e.code, "waiting", flush=True); time.sleep(35); continue
                        print("gemini", model, e.code, e.read()[:120], flush=True); break
                    except Exception as e:
                        print("gemini", model, repr(e)[:120], flush=True); time.sleep(10)
                if got is not None: break
            if got is None: break                            # this model can't finish the reel -> next model
            # a section much longer than its text usually means a line was read twice (or the instructions were read
            # aloud): retry the section a couple of times before giving up on the model
            lim = SR * (1.2 + cfg.get("len_factor", 0.085) * len(text))   # ~12+ chars/s of Hindi speech; a line read twice blows past this
            for _retry in range(3):
                if len(got) <= lim: break
                print("gemini", model, "section too long (%.1fs), retrying" % (len(got) / SR), flush=True)
                try: got = _trim(_gemini_call(model, text, [k for k in GKEYS if (model, k) not in dead][0]))
                except Exception as e: print("gemini retry failed", repr(e)[:80], flush=True); break
            if len(got) > lim: print("gemini", model, "section still too long, skipping model", flush=True); got = None; break
            np.save(cp, got); parts.append(got)
        if len(parts) == len(texts): print("gemini ok (per section):", model, flush=True); return parts
    return None
def gemini_script(texts):
    parts = gemini_segments(texts)
    if parts: return parts
    print("gemini: per-section quota not enough, trying one take", flush=True)
    os.makedirs("tts_cache", exist_ok=True)
    full = "\n\n".join(texts)
    for model in GEM_MODELS:
        cp = os.path.join("tts_cache", hashlib.sha1(f"{model}|{GEM_VOICE}|{full}".encode()).hexdigest() + ".npy")
        for attempt in range(2):                                        # save the 10/day quota: max 2 tries per model
            try:
                a = np.load(cp) if os.path.exists(cp) else _gemini_call(model, full)
                np.save(cp, a)
                parts = _split_on_pauses(a, texts)
                if parts: print("gemini ok:", model, flush=True); return parts
                print("gemini: couldn't split take from", model, "- retrying", flush=True); os.remove(cp); continue
            except urllib.error.HTTPError as e:
                body = e.read()[:300]
                print("gemini", model, e.code, body[:160], flush=True)
                if e.code in (500, 502, 503, 504): time.sleep(30 * (attempt + 1)); continue
                break                                                    # 429 (quota) or other -> next model
            except Exception as e:
                print("gemini", model, repr(e)[:160], flush=True); time.sleep(15)
    return None

_PV = None
def _piper1(text):
    global _PV
    from piper import PiperVoice, SynthesisConfig
    from scipy.signal import resample_poly
    if _PV is None:
        m = os.environ.get("PIPER_HI", "/home/claude/hitts/vits-piper-hi_IN-pratham-medium/hi_IN-pratham-medium.onnx")
        _PV = PiperVoice.load(m, config_path=m + ".json")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        _PV.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=0.9, noise_scale=0.85, noise_w_scale=1.0))
    buf.seek(0)
    with wave.open(buf, "rb") as wf:
        sr0 = wf.getframerate(); x = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    return _trim(resample_poly(x, 160, 147).astype(np.float32) if sr0 == 22050 else x)
def tts(text):
    parts = [p_.strip() for p_ in _re.split(r"(?<=[।?!])\s+", text) if p_.strip()]
    out = []
    for k, p_ in enumerate(parts):
        out.append(_piper1(p_))
        if k < len(parts) - 1: out.append(np.zeros(int(0.32 * SR), np.float32))
    return np.concatenate(out)

# timeline of segments: (kind, payload, spoken)
segs = [("hook", None, cfg["hook"]["spoken"])]
if cfg.get("intro"): segs.append(("intro", None, cfg["intro"].get("spoken", "")))   # branded channel intro (after the 1-second hook)
if cfg.get("prev_answer"): segs.append(("answer", None, cfg["prev_answer"]["spoken"]))   # answer to the previous reel's quiz
segs.append(("title", None, cfg["title_spoken"]))
for i, st in enumerate(cfg["steps"]):
    segs.append(("step", i, st["spoken"]))
if cfg.get("why"): segs.append(("why", None, cfg["why"]["spoken"]))   # optional (quick-news reels skip it)
if cfg.get("quiz"): segs.append(("quiz", None, cfg["quiz"]["spoken"]))
segs.append(("outro", None, cfg["outro"]["spoken"]))
if cfg.get("end"): segs.append(("end", None, cfg["end"].get("spoken", "")))         # sign-off card
_spoken_idx = [i for i, (_, _, sp) in enumerate(segs) if sp.strip()]       # empty "spoken" = silent section
_gp = gemini_script([segs[i][2] for i in _spoken_idx]) if VOICE == "gemini" else None
GEM_PARTS = None
if _gp:
    GEM_PARTS = [np.zeros(int(0.15 * SR), np.float32)] * len(segs)
    for i, part in zip(_spoken_idx, _gp): GEM_PARTS[i] = part
if VOICE == "gemini" and GEM_PARTS is None:
    print("WARNING: Gemini voice unavailable, falling back to Pratham", flush=True); VOICE = "pratham"
print("voice used:", VOICE, flush=True)
audio = []; T = []; t = 0.3
for si, (kind, p, sp) in enumerate(segs):
    a = GEM_PARTS[si] if GEM_PARTS else (tts(sp) if sp.strip() else np.zeros(int(0.15 * SR), np.float32)); pad = {"hook": 0.45, "answer": 0.7, "title": 0.35, "step": 0.6, "why": 0.5, "quiz": 0.25, "outro": 0.3, "intro": 0.25, "end": 0.5}[kind]
    extra = 6.0 if kind == "quiz" else 1.0 if kind == "end" else 0.4 if kind == "intro" else ((2.2 if cfg["outro"].get("next") else 1.2) if kind == "outro" else 0)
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
    if s["kind"] in ("title", "why", "quiz", "outro", "intro", "end"): place(whoosh(), max(0, s["start"] - 0.2))
    if s["kind"] == "intro": place(pop(0.3), s["start"] + 0.35)
    if s["kind"] == "step": place(pop(), s["start"])
    if s["kind"] == "answer": place(pop(), s["start"] + 0.5)
    if s["kind"] == "quiz":
        for k in range(len(cfg["quiz"]["options"])): place(pop(0.22), s["start"] + 0.6 + k * 0.35)
        for k in range(5): place(tick(), s["start"] + s["voice"] + 0.4 + k)
sf.write("voice_raw.wav", voice[:int(TOTAL * SR)], SR)
_vf = ("highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=5:release=80" if VOICE == "gemini" else
       f"asetrate={int(SR * 1.035)},aresample={SR},atempo={1 / 1.035:.5f},highpass=f=80,"
       "equalizer=f=200:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1.2:g=3,acompressor=threshold=-20dB:ratio=3:attack=5:release=80")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "voice_raw.wav", "-af", _vf, "-ar", str(SR), "voice.wav"], check=True)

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
# (7-story news reels need the last, tightest level so the stack stays clear of the handle/date footer)
for GAP, SLH, BOXW, PAD in ((58, 46, 820, 30), (40, 42, 880, 30), (28, 40, 920, 30), (14, 38, 940, 20)):
    BOX_W = BOXW; BOX_X = (W - BOX_W) // 2
    step_rects = []; y = 470
    for st in steps:
        sl, sh = lay(st["sub"], f_sub, BOX_W - 60, SLH)
        h = 70 + sh + PAD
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
        word = cfg["hook"]["word"]; base = 230
        while base > 90 and inter("InterDisplay-Black.otf", base).getlength(word) > 960: base -= 10   # auto-fit long words
        f = inter("InterDisplay-Black.otf", int(base * sc))
        d.text(((W - f.getlength(word)) / 2, 700 - (sc - 1) * 120), word, font=f, fill=ORANGE + (int(255 * e),))
        full = cfg["hook"]["full"]; n = int(len(full) * max(0, min(1, (tt - 0.4) / 1.4)))
        part = full[:n] + ("|" if (n < len(full) and int(t * 4) % 2 == 0) else "")
        d.text(((W - f_full.getlength(full)) / 2, 990), part, font=f_full, fill=WHITE)
        header(d)
    elif k in ("title", "step"):
        header(d)
        tl, th = lay(cfg["title"], f_title, 900, 80)
        te = ease((t - next(x for x in T if x["kind"] == "title")["start"] + 0.25) / 0.4)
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
            if j < NS - 1 and GAP >= 24:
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
    elif k == "answer":
        header(d); tt = t - s["start"]; e = ease(tt / 0.3); pa = cfg["prev_answer"]; GREEN = COLS["green"]
        ttl = "पिछले सवाल का जवाब"; f_q = hf(64)
        d.text(((W - f_q.getlength(ttl)) / 2, 380 - int(20 * (1 - e))), ttl, font=f_q, fill=GREEN + (int(255 * e),))
        ql, qh = lay(pa["q"], hf(44, 600), 860, 60)
        for ww, wx, wy in ql: d.text((110 + wx, 520 + wy), ww, font=hf(44, 600), fill=(200, 208, 225, int(255 * e)))
        ae = ease((tt - 0.5) / 0.3); yy = 520 + qh + 70
        if ae > 0:
            sc = 1 + 0.12 * (1 - ae)
            hgt = int(120 * sc); x0 = BOX_X - int(20 * (sc - 1) * 10); x1 = W - x0
            d.rounded_rectangle([x0, yy, x1, yy + hgt], radius=hgt // 2, fill=(14, 60, 36, int(255 * ae)), outline=GREEN + (int(255 * ae),), width=5)
            cx, cy = x0 + 70, yy + hgt // 2
            d.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], fill=GREEN + (int(255 * ae),))
            d.line([(cx - 18, cy + 2), (cx - 4, cy + 16), (cx + 20, cy - 14)], fill=BG + (255,), width=9, joint="curve")
            f_a = hf(52); d.text((cx + 70, cy - 36), pa["answer"], font=f_a, fill=WHITE + (int(255 * ae),))
            note = pa.get("note", "")
            if note:
                nl, _ = lay(note, f_sub, 860, 48)
                centered(d, nl, f_sub, yy + hgt + 50, (190, 200, 220, int(255 * ae)), 48)
        cta = "सही जवाब दिया? कमेंट में बताइए!"
        if tt > 1.6:
            ce = ease((tt - 1.6) / 0.3); fc2 = hf(40)
            d.text(((W - fc2.getlength(cta)) / 2, 1180), cta, font=fc2, fill=ORANGE + (int(255 * ce),))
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
            cta = "जवाब कमेंट में दें"; fc2 = hf(44); cw = fc2.getlength(cta) + 130   # room for the bouncing arrow
            d.rounded_rectangle([W / 2 - cw / 2, cy + 100, W / 2 + cw / 2, cy + 186], radius=43, fill=WHITE)
            d.text((W / 2 - cw / 2 + 40, cy + 112), cta, font=fc2, fill=BG)
            ax = W / 2 + cw / 2 - 48; ay = cy + 136 + 5 * np.sin(t * 8)
            d.polygon([(ax - 14, ay), (ax + 14, ay), (ax, ay + 20)], fill=ORANGE)
    elif k == "intro":                           # branded channel sting
        tt = t - s["start"]; e = ease(tt / 0.45); sc = 1.35 - 0.35 * e
        it = cfg["intro"]
        bw = int(110 * ease(tt / 0.6))
        for j, c in enumerate([ORANGE, WHITE, (19, 136, 8)]):
            cx = W / 2 + (j - 1) * 130
            d.rectangle([cx - bw / 2, 700, cx + bw / 2, 714], fill=c)
        fb = inter("InterDisplay-Black.otf", int(112 * sc))
        d.text(((W - fb.getlength("THE DAILY BRIEF")) / 2, 760 - (sc - 1) * 80), "THE DAILY BRIEF", font=fb, fill=WHITE + (int(255 * e),))
        le = ease((tt - 0.35) / 0.4)
        if le > 0:
            ln = it.get("line", ""); fl_ = hf(50)
            d.text(((W - fl_.getlength(ln)) / 2, 920 + int(20 * (1 - le))), ln, font=fl_, fill=ORANGE + (int(255 * le),))
        live = "LIVE"; fL = inter("Inter-Bold.otf", 34); lw = fL.getlength(live) + 70
        blink = 255 if int(t * 2) % 2 == 0 else 120
        d.rounded_rectangle([W / 2 - lw / 2, 560, W / 2 + lw / 2, 616], radius=28, fill=(220, 40, 50, int(255 * e)))
        d.ellipse([W / 2 - lw / 2 + 20, 580, W / 2 - lw / 2 + 36, 596], fill=(255, 255, 255, blink))
        d.text((W / 2 - lw / 2 + 48, 568), live, font=fL, fill=WHITE + (int(255 * e),))
        dt = cfg.get("date_label", ""); fd = inter("Inter-Bold.otf", 34)
        d.text(((W - fd.getlength(dt)) / 2, 1020), dt, font=fd, fill=GREY + (int(255 * le),) if le > 0 else GREY + (0,))
    elif k == "end":                             # sign-off card
        tt = t - s["start"]; e = ease(tt / 0.4); en = cfg["end"]
        for j, c in enumerate([ORANGE, WHITE, (19, 136, 8)]):
            d.rectangle([W / 2 - 150 + j * 104, 620, W / 2 - 60 + j * 104, 632], fill=c + (int(255 * e),))
        big = en.get("line", "मिलते हैं कल!"); fbg = hf(96)
        d.text(((W - fbg.getlength(big)) / 2, 680 + int(30 * (1 - e))), big, font=fbg, fill=ORANGE + (int(255 * e),))
        fb = inter("InterDisplay-Black.otf", 70)
        d.text(((W - fb.getlength("THE DAILY BRIEF")) / 2, 860), "THE DAILY BRIEF", font=fb, fill=WHITE + (int(255 * e),))
        sub = en.get("sub", ""); 
        if sub:
            fs_ = hf(42, 600); d.text(((W - fs_.getlength(sub)) / 2, 980), sub, font=fs_, fill=(200, 210, 230, int(255 * e)))
        fd = hf(40, 600); hl = HANDLE
        d.text(((W - fd.getlength(hl)) / 2, 1060), hl, font=fd, fill=GREY + (int(255 * e),))
        nx = en.get("next")                      # what comes next (time + topic)
        if nx:
            ne = ease((tt - 0.5) / 0.35)
            if ne > 0:
                y0 = 1170 + int(40 * (1 - ne)); col = COLS["blue"]
                tl, th = lay(nx["topic"], hf(54), 820, 66); hgt = 110 + th
                glow = int(80 + 60 * np.sin(t * 5))
                d.rounded_rectangle([BOX_X - 8, y0 - 8, BOX_X + BOX_W + 8, y0 + hgt + 8], radius=30, outline=col + (int(glow * ne),), width=6)
                d.rounded_rectangle([BOX_X, y0, BOX_X + BOX_W, y0 + hgt], radius=26, fill=(16, 22, 48, int(255 * ne)), outline=col + (int(255 * ne),), width=3)
                lab = nx.get("label", "अगली reel"); fl2 = hf(36, 600)
                d.text(((W - fl2.getlength(lab)) / 2, y0 + 20), lab, font=fl2, fill=ORANGE + (int(255 * ne),))
                centered(d, tl, hf(54), y0 + 78, WHITE + (int(255 * ne),), 66)
        if TOTAL - t < 0.7:
            d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * (1 - (TOTAL - t) / 0.7))))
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
        nx = o.get("next")                       # teaser of the next reel
        if nx:
            ne = ease((tt - 0.6) / 0.35)
            if ne > 0:
                y0 = 1190 + int(40 * (1 - ne)); col = COLS["blue"]
                tl, th = lay(nx["topic"], hf(54), 820, 66)
                hgt = 110 + th
                glow = int(80 + 60 * np.sin(t * 5))
                d.rounded_rectangle([BOX_X - 8, y0 - 8, BOX_X + BOX_W + 8, y0 + hgt + 8], radius=30, outline=col + (int(glow * ne),), width=6)
                d.rounded_rectangle([BOX_X, y0, BOX_X + BOX_W, y0 + hgt], radius=26, fill=(16, 22, 48, int(255 * ne)), outline=col + (int(255 * ne),), width=3)
                lab = nx.get("label", "अगली reel"); fl2 = hf(36, 600)
                d.text(((W - fl2.getlength(lab)) / 2, y0 + 20), lab, font=fl2, fill=ORANGE + (int(255 * ne),))
                centered(d, tl, hf(54), y0 + 78, WHITE + (int(255 * ne),), 66)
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
