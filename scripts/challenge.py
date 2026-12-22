"""Cinematic story reel: animated map (India's official boundaries), glowing countries, arcs, rolling numbers,
growing bars and word-by-word kinetic text, Gemini "Puck" Hinglish voice.

python3 scripts/story.py WORKDIR config.json [stills]

Config: {"output", "handle", "date_label", "scenes": [scene, ...]}
scene = {"spoken": "...",                       # one Gemini request per scene (exact sync)
         "cam": [lon, lat, zoom],               # zoom: 1 = whole world fits the width, 4 = region, 9 = country
         "hl": {"China": "gold"},               # countries to light up (India-view Natural Earth names)
         "dim": 0.0-1.0,                        # darken the map behind charts/text
         "text": ["line with *gold* words", ...],   # word-by-word kinetic text (top area unless "text_y")
         "text_y": 300,
         "num": {"to": 91, "suffix": "%", "prefix": "", "label": "refining", "dec": 0, "y": 900},
         "bars": [["China", 44, "white"], ["India", 6.9, "gold"]], "bar_unit": "Mt",
         "arcs": [[[lon, lat], [lon, lat]], ...],
         "pins": [[lon, lat, "label"]],
         "chips": ["Neodymium", ...],            # pill tags that pop in
         "kind": "brand" | "answer" | "quiz" | "follow" | "end" | "map",
         ...kind-specific fields (see draw_* functions)}
"""
import json, os, subprocess, sys, math
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1080, 1920, 30, 24000
cfg = json.load(open(os.path.abspath(sys.argv[2])))
OUT = os.path.abspath(cfg["output"]); HANDLE = cfg.get("handle", "@thedailybrief.ayush")
work = sys.argv[1]; os.makedirs(work, exist_ok=True); os.chdir(work)
STILLS = len(sys.argv) > 3 and sys.argv[3] == "stills"

# ---------------- voice (shared with explainer.py) ----------------
src = open(os.path.join(HERE, "explainer.py"), encoding="utf-8").read()
vstart = src.index("# ---------------- voice ----------------"); vend = src.index("_PV = None")
exec(src[vstart:vend])
if cfg.get("gemini_style"): GEM_STYLE = cfg["gemini_style"] + "\n\nTRANSCRIPT:\n"
scenes = cfg["scenes"]
texts = [s["spoken"] for s in scenes]
def _voiced(texts):
    # scenes may carry their own Gemini voice ("voice": "Fenrir") for character dialogue
    global GEM_VOICE
    if not any(sc.get("voice") for sc in scenes): return gemini_script(texts)
    base = GEM_VOICE; out = [None] * len(texts); groups = {}
    for i, sc in enumerate(scenes): groups.setdefault(sc.get("voice", base), []).append(i)
    for v, idx in groups.items():
        GEM_VOICE = v; got = gemini_script([texts[i] for i in idx])
        if got is None: GEM_VOICE = base; return None
        for i, a in zip(idx, got): out[i] = a
    GEM_VOICE = base; return out
parts = _voiced(texts) if VOICE == "gemini" else None
if parts is None:
    sys.exit("voice failed: no Gemini audio (check ~/.gemini_key quota)")
print("voice used:", VOICE, flush=True)
if cfg.get("tempo"):
    _np = []
    for _k, _a in enumerate(parts):
        sf.write("_t_in.wav", _a, SR)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "_t_in.wav", "-af", f"atempo={cfg['tempo']}", "_t_out.wav"], check=True)
        _np.append(sf.read("_t_out.wav", dtype="float32")[0])
    parts = _np

# ---------------- timeline ----------------
T = []; t = 0.2
for s, a in zip(scenes, parts):
    d = len(a) / SR
    extra = {"quiz": 4.6, "lock": 3.2, "end": 1.2, "brand": 0.3}.get(s.get("kind", "challenge"), 0.35)
    T.append(dict(s=s, start=t, voice=d, end=t + d + extra, audio=a)); t += d + extra
TOTAL = round(t * FPS) / FPS
voice = np.zeros(int(TOTAL * SR) + SR, np.float32)
for x in T:
    i0 = int(x["start"] * SR); voice[i0:i0 + len(x["audio"])] += x["audio"]
print("total", round(TOTAL, 1), flush=True)

rng = np.random.default_rng(3)
def pop(g=0.25):
    tt = np.arange(int(0.16 * SR)) / SR; return (np.sin(2 * np.pi * (700 + 900 * tt) * tt) * np.exp(-tt * 26) * g).astype(np.float32)
def whoosh(g=0.3):
    n = int(0.45 * SR); x = rng.standard_normal(n).astype(np.float32); y = np.zeros(n, np.float32); v = 0
    for k in range(n): a_ = 0.02 + 0.25 * k / n; v += a_ * (x[k] - v); y[k] = v
    return (y / (np.abs(y).max() + 1e-9) * np.sin(np.pi * np.arange(n) / n) ** 2 * g).astype(np.float32)
def tick(g=0.22):
    tt = np.arange(int(0.03 * SR)) / SR; return (rng.standard_normal(len(tt)) * np.exp(-tt * 300) * g).astype(np.float32)
def place(clip, at):
    i0 = int(at * SR); m = min(len(clip), len(voice) - i0)
    if m > 0: voice[i0:i0 + m] += clip[:m]
for x in T:
    place(whoosh(), max(0, x["start"] - 0.25))
    k = x["s"].get("kind", "map")
    if x["s"].get("num") or x["s"].get("bars"): place(pop(0.2), x["start"] + 0.3)
    if k == "quiz":
        for j in range(5): place(tick(), x["start"] + x["voice"] + 0.3 + j)
    if k == "lock":
        for j in range(3): place(tick(), x["start"] + x["voice"] + 0.2 + j)
sf.write("voice_raw.wav", voice[:int(TOTAL * SR)], SR)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "voice_raw.wav", "-af",
                "highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=5:release=80", "-ar", str(SR), "voice.wav"], check=True)

# ---------------- fonts & colours ----------------
FD = os.path.join(HERE, "fonts"); INTER = "/usr/share/fonts/opentype/inter/"
_fc = {}
def font(kind, size):
    k = (kind, size)
    if k not in _fc:
        path = {"light": INTER + "Inter-Light.otf", "thin": INTER + "Inter-ExtraLight.otf", "bold": INTER + "Inter-SemiBold.otf",
                "black": INTER + "InterDisplay-Black.otf", "serif": os.path.join(FD, "PlayfairDisplay-Italic.ttf"),
                "hi": os.path.join(FD, "Hind-600.ttf"), "hib": os.path.join(FD, "Hind-700.ttf")}[kind]
        if not os.path.exists(path): path = INTER + "Inter-Regular.otf"
        _fc[k] = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    return _fc[k]
WHITE = (246, 244, 236); GOLD = (247, 196, 86); CREAM = (255, 236, 190); RED = (230, 60, 70)
COL = {"gold": GOLD, "white": (210, 222, 255), "blue": (120, 170, 255), "red": (240, 110, 100), "green": (110, 220, 150)}
def isdeva(w): return any("\u0900" <= c <= "\u097f" for c in w)

def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def easeio(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

# ---------------- map ----------------
WORLD = np.load(os.path.join(HERE, "data", "world_ind.npy"), allow_pickle=True).item()
def merc(lat): lat = np.clip(lat, -80, 84); return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))
BG0 = np.zeros((H, W, 3), np.uint8)
yy, xx = np.mgrid[0:H, 0:W]
r = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
for c, (a, b) in enumerate(((22, 8), (50, 16), (150, 70))):          # BGR? we work in RGB: (R,G,B)
    pass
BG0[..., 0] = np.clip(22 - r * 20, 4, 30).astype(np.uint8)
BG0[..., 1] = np.clip(52 - r * 50, 10, 60).astype(np.uint8)
BG0[..., 2] = np.clip(170 - r * 160, 50, 180).astype(np.uint8)
GRID = BG0.copy()
for gx in range(0, W, 90): cv2.line(GRID, (gx, 0), (gx, H), (40, 70, 190), 1, cv2.LINE_AA)
for gy in range(0, H, 90): cv2.line(GRID, (0, gy), (W, gy), (40, 70, 190), 1, cv2.LINE_AA)
BG0 = cv2.addWeighted(BG0, 0.86, GRID, 0.14, 0)

LAND = (52, 96, 214); EDGE = (118, 156, 240)
def cam_xform(cam):
    lon0, lat0, z = cam
    s = W / 360.0 * z                                            # px per degree (longitude)
    return lon0, merc(lat0), s
def to_px(lon, lat, cam):
    lon0, m0, s = cam_xform(cam)
    return np.stack([(np.asarray(lon) - lon0) * s + W / 2, -(merc(np.asarray(lat)) - m0) * s + H * 0.47], -1)
def draw_map(cam, hl, hl_amt, dim):
    img = BG0.copy()
    lon0, m0, s = cam_xform(cam)
    key = "hi" if s > 9 else "lo"
    land = np.zeros((H, W), np.uint8); glow = np.zeros((H // 4, W // 4, 3), np.float32)
    hl_polys = []
    span = W / s / 2 + 5
    for name, rs in WORLD.items():
        for ring in rs[key]:
            if ring[:, 0].max() < lon0 - span - 20 or ring[:, 0].min() > lon0 + span + 20: continue
            p = to_px(ring[:, 0], ring[:, 1], cam).astype(np.int32)
            if p[:, 1].max() < -50 or p[:, 1].min() > H + 50: continue
            if name in hl: hl_polys.append((name, p))
            else: cv2.fillPoly(img, [p], LAND, cv2.LINE_AA); cv2.polylines(img, [p], True, EDGE, 1, cv2.LINE_AA)
    for name, p in hl_polys:
        col = np.array(COL.get(hl[name], GOLD), np.float32)
        base = np.array(LAND, np.float32)
        c = tuple(int(v) for v in base + (col - base) * hl_amt)
        cv2.fillPoly(img, [p], c, cv2.LINE_AA); cv2.polylines(img, [p], True, (255, 240, 200), 2, cv2.LINE_AA)
        q = (p / 4).astype(np.int32); cv2.fillPoly(glow, [q], tuple(float(v) * hl_amt for v in col), cv2.LINE_AA)
    if hl_polys:
        glow = cv2.GaussianBlur(glow, (0, 0), 9)
        img = cv2.add(img, cv2.resize(np.clip(glow * 0.9, 0, 255).astype(np.uint8), (W, H)))
    if dim > 0: img = (img.astype(np.float32) * (1 - 0.65 * dim)).astype(np.uint8)
    return img

# ---------------- satellite style ----------------
SAT = cv2.cvtColor(cv2.imread(os.path.join(HERE, "data", "earth4k.jpg")), cv2.COLOR_BGR2RGB)
SAT = cv2.convertScaleAbs(SAT, alpha=0.62, beta=0)
SH_, SW_ = SAT.shape[:2]
VIG = np.clip(1.15 - 0.9 * r, 0.35, 1.0).astype(np.float32)[..., None]
VIG8 = (VIG * 255).astype(np.uint8)
FLAGS = {}
def flag_img(code):
    if code not in FLAGS:
        FLAGS[code] = cv2.cvtColor(cv2.imread(os.path.join(HERE, "data", "flags", code + ".png")), cv2.COLOR_BGR2RGB)
    return FLAGS[code]
def sat_bg(cam):
    lon0, m0, s = cam_xform(cam)
    xs = lon0 + (np.arange(W, dtype=np.float32) - W / 2) / s
    ms = m0 - (np.arange(H, dtype=np.float32) - H * 0.47) / s
    lat = np.degrees(2 * np.arctan(np.exp(np.radians(ms))) - np.pi / 2)
    sx = ((xs + 180) / 360 * SW_) % SW_
    sy = np.clip((90 - lat) / 180 * SH_, 0, SH_ - 1)
    mx = np.broadcast_to(sx[None, :], (H, W)).astype(np.float32)
    my = np.broadcast_to(sy[:, None], (H, W)).astype(np.float32)
    img = cv2.remap(SAT, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return cv2.multiply(img, cv2.merge([VIG8] * 3), scale=1 / 255)
def easeback(x):
    x = max(0.0, min(1.0, x)); c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def draw_sat(cam, flags, amt, dim, pop_k):
    img = sat_bg(cam)
    lon0, m0, s = cam_xform(cam)
    key = "hi" if s > 9 else "lo"
    span = W / s / 2 + 5
    borders = img.copy(); groups = {}
    for name, rs in WORLD.items():
        for ring in rs[key]:
            if ring[:, 0].max() < lon0 - span - 20 or ring[:, 0].min() > lon0 + span + 20: continue
            p = to_px(ring[:, 0], ring[:, 1], cam).astype(np.float32)
            if p[:, 1].max() < -50 or p[:, 1].min() > H + 50: continue
            if name in flags: groups.setdefault(flags[name], []).append(p)
            else: cv2.polylines(borders, [p.astype(np.int32)], True, (235, 235, 235), 1, cv2.LINE_AA)
    img = cv2.addWeighted(img, 0.72, borders, 0.28, 0)
    if dim > 0: img = cv2.convertScaleAbs(img, alpha=1 - 0.6 * dim)
    if amt <= 0: return img
    for code, polys in groups.items():
        allp = np.concatenate(polys); x0, y0 = allp.min(0); x1, y1 = allp.max(0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sc = 0.82 + 0.18 * easeback(pop_k)
        lift = int(16 * min(1, pop_k * 1.5))
        ps = [((p - [cx, cy]) * sc + [cx, cy - lift]).astype(np.int32) for p in polys]
        mask = np.zeros((H, W), np.uint8); cv2.fillPoly(mask, ps, 255, cv2.LINE_AA)
        # shadow
        sh = np.roll(np.roll(mask, 18, 0), 10, 1); sh = cv2.GaussianBlur(sh, (0, 0), 14)
        img = (img.astype(np.float32) * (1 - 0.6 * amt * sh[..., None] / 255)).astype(np.uint8)
        # white outline + glow
        ol = cv2.dilate(mask, np.ones((9, 9), np.uint8))
        gl = cv2.GaussianBlur(cv2.resize(ol, (W // 4, H // 4)), (0, 0), 6); gl = cv2.resize(gl, (W, H))
        a = (np.maximum(ol, (gl * 0.8).astype(np.uint8)).astype(np.float32) / 255 * amt)[..., None]
        img = (img * (1 - a) + 255 * a).astype(np.uint8)
        # flag fill (cover the group's bbox)
        bx0, by0 = int(max(0, (x0 - cx) * sc + cx)), int(max(0, (y0 - cy) * sc + cy - lift))
        bx1, by1 = int(min(W, (x1 - cx) * sc + cx)), int(min(H, (y1 - cy) * sc + cy - lift))
        fw, fh = int((x1 - x0) * sc) + 2, int((y1 - y0) * sc) + 2
        if code == "in":
            # tricolour: 3 equal bands over the country's height, chakra centred on the mainland
            big_p = max(ps, key=lambda q: abs(cv2.contourArea(q)))
            M = cv2.moments(big_p); mcx = M["m10"] / max(M["m00"], 1)
            flr = np.empty((fh, fw, 3), np.uint8); b = fh / 3
            flr[:int(b)] = (255, 153, 51); flr[int(b):int(2 * b)] = (255, 255, 255); flr[int(2 * b):] = (19, 136, 8)
            src = flag_img("in"); hh_, ww_ = src.shape[:2]; cr = int(hh_ * 0.135)
            ch = src[hh_ // 2 - cr:hh_ // 2 + cr, ww_ // 2 - cr:ww_ // 2 + cr]
            dia = max(8, int(min(b * 0.9, fw * 0.3)))
            ch = cv2.resize(ch, (dia, dia), interpolation=cv2.INTER_AREA)
            cm = np.zeros((dia, dia), np.uint8); cv2.circle(cm, (dia // 2, dia // 2), dia // 2, 255, -1, cv2.LINE_AA)
            ox_c = int(mcx - ((x0 - cx) * sc + cx)) - dia // 2; oy_c = int(1.5 * b) - dia // 2
            ox_c = min(max(ox_c, 0), fw - dia)
            reg = flr[oy_c:oy_c + dia, ox_c:ox_c + dia]; m_ = (cm.astype(np.float32) / 255)[..., None]
            flr[oy_c:oy_c + dia, ox_c:ox_c + dia] = (reg * (1 - m_) + ch * m_).astype(np.uint8)
            ox = int((x0 - cx) * sc + cx); oy = int((y0 - cy) * sc + cy - lift)
        else:
            fl = flag_img(code); k = max(fw / fl.shape[1], fh / fl.shape[0])
            flr = cv2.resize(fl, (max(1, int(fl.shape[1] * k)), max(1, int(fl.shape[0] * k))), interpolation=cv2.INTER_AREA)
            ox = int((x0 - cx) * sc + cx) - (flr.shape[1] - fw) // 2; oy = int((y0 - cy) * sc + cy - lift) - (flr.shape[0] - fh) // 2
        if bx1 > bx0 and by1 > by0:
            sub = flr[max(0, by0 - oy):by1 - oy, max(0, bx0 - ox):bx1 - ox]
            hh, ww = sub.shape[:2]
            m = (mask[by0:by0 + hh, bx0:bx0 + ww].astype(np.float32) / 255 * amt)[..., None]
            reg = img[by0:by0 + hh, bx0:bx0 + ww]
            img[by0:by0 + hh, bx0:bx0 + ww] = (reg * (1 - m) + sub * m).astype(np.uint8)
    return img

EMO = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
_emc = {}
def emoji_img(ch, size):
    k = (ch, size)
    if k not in _emc:
        im = Image.new("RGBA", (150, 150)); ImageDraw.Draw(im).text((10, 10), ch, font=EMO, embedded_color=True)
        im = im.crop(im.getbbox()); s_ = size / max(im.size)
        im = im.resize((int(im.width * s_), int(im.height * s_)), Image.LANCZOS)
        sh = Image.new("RGBA", (im.width + 60, im.height + 60)); sh.paste((0, 0, 0, 150), (30, 40), im)
        from PIL import ImageFilter
        sh = sh.filter(ImageFilter.GaussianBlur(14)); sh.alpha_composite(im, (30, 30)); _emc[k] = sh
    return _emc[k]

def lerp_cam(a, b, k):
    k = easeio(k)
    # zoom interpolates in log space for a smooth fly
    z = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * k)
    return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, z]

# ---------------- text ----------------
def tokens(line):
    out = []
    for w in line.split():
        gold = w.startswith("*") and w.endswith("*") and len(w) > 2
        out.append((w.strip("*"), gold))
    return out
def word_font(w, gold, size):
    if gold: return font("hib", int(size * 1.08)) if isdeva(w) else font("serif", int(size * 1.18))
    return font("hi", size) if isdeva(w) else font("light", size)
def draw_lines(d, lines, y0, size, progress, align="center", x0=None):
    """Word-by-word reveal; progress 0..1 over all words."""
    allw = sum(len(tokens(l)) for l in lines); shown = progress * allw; idx = 0; y = y0
    for line in lines:
        tk = tokens(line); fs = [word_font(w, g, size) for w, g in tk]
        sp = font("light", size).getlength(" ")
        widths = [f.getlength(w) for (w, g), f in zip(tk, fs)]
        tw = sum(widths) + sp * (len(tk) - 1)
        x = (W - tw) / 2 if align == "center" else x0
        for (w, g), f, wd in zip(tk, fs, widths):
            a = max(0.0, min(1.0, shown - idx)); idx += 1
            if a > 0:
                dy = int(18 * (1 - ease(a)))
                yo = -int(size * 0.18) if (g and not isdeva(w)) else 0
                d.text((x, y + dy + yo), w, font=f, fill=(GOLD if g else WHITE) + (int(255 * ease(a)),),
                       stroke_width=4, stroke_fill=(0, 0, 0, int(200 * ease(a))))
            x += wd + sp
        y += int(size * 1.32)
    return y

def fmt(v, dec):
    s = f"{v:,.{dec}f}" if dec else f"{int(round(v)):,}"
    return s

# ---------------- frame ----------------
def scene_at(t):
    for i, x in enumerate(T):
        if t < x["end"] or i == len(T) - 1: return i, x
def cam_of(i):
    for j in range(i, -1, -1):
        if T[j]["s"].get("cam"): return T[j]["s"]["cam"]
    return [20, 20, 1.0]


# ======================= challenge style =======================
CYAN = (70, 225, 235); ORANGE = (245, 165, 70); DIMW = (150, 160, 170)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
# studio backdrop: deep navy, soft key light behind the subject, perspective floor grid, grain
_d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - 760) / (H * 0.36)) ** 2)
_spot = np.exp(-_d ** 2 * 1.6)
_edge = np.array([4, 7, 14], np.float32); _mid = np.array([14, 34, 58], np.float32); _hot = np.array([30, 70, 105], np.float32)
_bg = _edge + (_mid - _edge) * np.clip(_spot * 1.3, 0, 1)[..., None] + (_hot - _mid) * (_spot ** 4)[..., None]
_vig = np.clip(1 - 0.5 * np.clip(_d - 0.6, 0, 2), 0.35, 1)
_BASE = np.clip(_bg * _vig[..., None], 0, 255).astype(np.uint8)
_HOR = 1290
def _floor(off):
    im = np.zeros((H, W), np.uint8)
    for k in range(-14, 15):                                  # rays to the vanishing point
        x0 = W / 2 + k * 150
        cv2.line(im, (int(W / 2 + k * 6), _HOR), (int(W / 2 + (x0 - W / 2) * 5), H + 2400), 255, 2, cv2.LINE_AA)
    for j in range(16):                                       # cross lines, perspective-spaced, scrolling
        z = (j + off) / 16.0
        y = int(_HOR + (H - _HOR) * z ** 2.2)
        cv2.line(im, (0, y), (W, y), 255, 2, cv2.LINE_AA)
    f = np.clip((yy - _HOR) / (H - _HOR), 0, 1)
    fade = (f ** 0.8) * np.exp(-((xx - W / 2) / (W * 0.55)) ** 2) * 0.22
    return (im.astype(np.float32) * fade)
_FLOORS = []
for q in range(30):
    g_ = _floor(q / 30.0)
    _FLOORS.append(np.clip(g_[..., None] * np.array([0.35, 0.8, 1.0]), 0, 255).astype(np.uint8))
_hl = np.exp(-((yy - _HOR) / 3.5) ** 2) * np.exp(-((xx - W / 2) / (W * 0.4)) ** 2) * 70  # horizon glow line
_HL = np.clip(_hl[..., None] * np.array([0.5, 0.9, 1.0]), 0, 255).astype(np.uint8)
_rg = np.random.default_rng(5)
_GRAIN = [(_rg.integers(0, 4, (H, W, 1), dtype=np.uint8).repeat(3, 2)) for _ in range(4)]
_P = _rg.uniform([0, 0, 0.3, 2], [W, _HOR, 1.0, 6], (40, 4))      # dust motes x,y,alpha,size
def background(t):
    img = cv2.add(_BASE, _FLOORS[int(t * 12) % 30]); img = cv2.add(img, _HL)
    img = cv2.add(img, _GRAIN[int(t * 24) % 4]); img = cv2.subtract(img, _GRAIN[(int(t * 24) + 2) % 4])
    for px, py, pa, ps in _P:
        y = (py - t * 14 * ps / 4) % _HOR; x = px + 18 * math.sin(t * 0.4 + py)
        cv2.circle(img, (int(x), int(y)), int(ps / 2) + 1, (int(60 * pa), int(130 * pa), int(170 * pa)), -1, cv2.LINE_AA)
    return img

def tfont(s, size):
    return font("hib" if isdeva(s) else "black", size)

def ctext(d, s, y, size, col, alpha=255, stroke=0):
    f = tfont(s, size); w = f.getlength(s)
    while w > W - 100: size = int(size * 0.92); f = tfont(s, size); w = f.getlength(s)
    d.text(((W - w) / 2, y), s, font=f, fill=col + (alpha,), stroke_width=stroke, stroke_fill=(0, 0, 0, alpha))
    return w

def flag_face(code, R):
    fl = flag_img(code); hh_, ww_ = fl.shape[:2]; side = min(hh_, ww_)
    cr = fl[(hh_ - side) // 2:(hh_ + side) // 2, (ww_ - side) // 2:(ww_ + side) // 2]
    cr = Image.fromarray(cv2.resize(cr, (2 * R, 2 * R), interpolation=cv2.INTER_AREA)).convert("RGBA")
    mk = Image.new("L", (2 * R, 2 * R)); ImageDraw.Draw(mk).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
    out = Image.new("RGBA", (2 * R + 20, 2 * R + 20)); out.paste(cr, (10, 10), mk)
    dd = ImageDraw.Draw(out); c = R + 10
    dd.ellipse([10, 10, 10 + 2 * R, 10 + 2 * R], outline=(255, 255, 255, 255), width=max(4, R // 16))
    er, ex, ey = R * 0.2, R * 0.33, c - R * 0.1
    for sx in (-1, 1):
        x = c + sx * ex
        dd.ellipse([x - er, ey - er * 1.25, x + er, ey + er * 1.25], fill="white", outline=(20, 20, 20), width=3)
        pr = er * 0.5; dd.ellipse([x - pr, ey - pr, x + pr, ey + pr], fill=(15, 15, 15))
    return out


# ---------------- real 3D globe (ray-sphere, lit) ----------------
_EARTH = cv2.imread(os.path.join(HERE, "data", "earth4k.jpg"))[:, :, ::-1]
_EARTH = cv2.resize(_EARTH, (2048, 1024), interpolation=cv2.INTER_AREA).astype(np.uint8)
_GC = {}
def _gsetup(R):
    if R in _GC: return _GC[R]
    yy_, xx_ = np.mgrid[-R - 40:R + 40, -R - 40:R + 40].astype(np.float32)
    nx, ny = xx_ / R, -yy_ / R; r2 = nx * nx + ny * ny; inside = r2 <= 1
    nz = np.sqrt(np.clip(1 - r2, 0, 1))
    L = np.array([-0.55, 0.45, 0.70]); L /= np.linalg.norm(L)
    lam = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    Hh = L + np.array([0, 0, 1.0]); Hh /= np.linalg.norm(Hh)
    spec = np.clip(nx * Hh[0] + ny * Hh[1] + nz * Hh[2], 0, 1) ** 40
    shade = (0.18 + 0.95 * lam)[..., None]
    rim = np.exp(-((np.sqrt(r2) - 1.0) / 0.035) ** 2) * (np.sqrt(r2) > 0.96)
    _GC[R] = (nx, ny, nz, inside, shade, spec, rim)
    return _GC[R]
def _rot(lon0, lat0):
    a, b = math.radians(lon0), math.radians(lat0)
    Ry = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    return Rx @ Ry       # world -> camera
def ll2v(lon, lat):
    lo, la = math.radians(lon), math.radians(lat)
    return np.array([math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo)])
def draw_globe(ov, g, tt, t):
    R = g.get("r", 380); cx, cy = W // 2, g.get("y", 820)
    k = easeio(tt / max(0.1, g.get("dur", 3.0)))
    lon0 = g["rot"][0] + (g["rot"][1] - g["rot"][0]) * k + 1.5 * tt
    lat0 = g.get("lat", 20); M = _rot(lon0, lat0); Mi = M.T
    nx, ny, nz, inside, shade, spec, rim = _gsetup(R)
    wx = Mi[0, 0] * nx + Mi[0, 1] * ny + Mi[0, 2] * nz
    wy = Mi[1, 0] * nx + Mi[1, 1] * ny + Mi[1, 2] * nz
    wz = Mi[2, 0] * nx + Mi[2, 1] * ny + Mi[2, 2] * nz
    lon = np.arctan2(wx, wz); lat = np.arcsin(np.clip(wy, -1, 1))
    mx = ((lon / np.pi + 1) * 0.5 * 2048).astype(np.float32); my = ((0.5 - lat / np.pi) * 1024).astype(np.float32)
    tex = cv2.remap(_EARTH, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.float32)
    tex = tex * 1.15 * shade + spec[..., None] * np.array([200, 220, 255]) * 0.55
    atm = rim[..., None] * np.array([80, 200, 255]) * 0.9
    col = np.clip(tex + atm * 0.5, 0, 255)
    a = inside.astype(np.float32) + rim * 0.85 * (~inside)
    a = cv2.GaussianBlur(a, (3, 3), 0)
    col = np.where(inside[..., None], col, atm)
    rgba = np.dstack([col, a * 255]).astype(np.uint8)
    S = rgba.shape[0]; gim = Image.fromarray(rgba, "RGBA")
    # outer glow
    gl = Image.new("RGBA", (S, S)); ImageDraw.Draw(gl).ellipse([40 - 18, 40 - 18, S - 40 + 18, S - 40 + 18], fill=(60, 180, 255, 90))
    gl = gl.filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(28))
    sc = easeback(min(1, tt / 0.6)) if g.get("pop", True) else 1
    if sc < 0.999:
        n = max(8, int(S * sc)); gim = gim.resize((n, n)); gl = gl.resize((n, n))
    else: n = S
    shd = Image.new("RGBA", (W, 260)); ImageDraw.Draw(shd).ellipse([cx - n * 0.32, 90, cx + n * 0.32, 150], fill=(0, 0, 0, 170))
    ov.alpha_composite(shd.filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(22)), (0, int(cy + n * 0.42 - 60)))
    ov.alpha_composite(gl, (cx - n // 2, cy - n // 2)); ov.alpha_composite(gim, (cx - n // 2, cy - n // 2))
    d = ImageDraw.Draw(ov)
    def proj(v):
        c = M @ v; return cx + c[0] * R * sc, cy - c[1] * R * sc, c[2]
    # arcs (great circle lifted above surface)
    for j, (A, B) in enumerate(g.get("arcs", [])):
        p = min(1, max(0, (tt - 0.5 - j * 0.35) / 1.0))
        if p <= 0: continue
        va, vb = ll2v(*A), ll2v(*B); om = math.acos(max(-1, min(1, va @ vb)))
        pts = []
        for q in np.linspace(0, p, 40):
            v = (math.sin((1 - q) * om) * va + math.sin(q * om) * vb) / math.sin(om)
            v = v * (1 + 0.10 * math.sin(math.pi * q)); pts.append(proj(v))
        for w_, al in ((14, 50), (8, 110), (4, 255)):
            for a_, b_ in zip(pts, pts[1:]):
                if a_[2] > -0.15 and b_[2] > -0.15:
                    d.line([a_[0], a_[1], b_[0], b_[1]], fill=ORANGE + (al,), width=w_)
        hx, hy, hz = pts[-1]
        if hz > 0: d.ellipse([hx - 10, hy - 10, hx + 10, hy + 10], fill=(255, 240, 200, 255))
    for j, (lo, la, code) in enumerate(g.get("pins", [])):
        x_, y_, z_ = proj(ll2v(lo, la))
        if z_ < 0.15: continue
        kk = easeback(min(1, max(0, (tt - 0.4 - j * 0.2) / 0.4)))
        if kk <= 0: continue
        rr = max(6, int(g.get("pin_r", 46) * kk * (0.7 + 0.3 * z_)))
        img = badge3d(code, rr); ov.alpha_composite(img, (int(x_ - img.width / 2), int(y_ - img.height - 6)))

def badge3d(code, R):
    """flag face with drop shadow, glossy highlight and bevel ring -> reads as a 3D token"""
    face = flag_face(code, R); S = face.width + 40
    out = Image.new("RGBA", (S, S + 20))
    sh = Image.new("RGBA", (S, S + 20)); ImageDraw.Draw(sh).ellipse([30, 40, S - 10, S + 10], fill=(0, 0, 0, 150))
    out.alpha_composite(sh.filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(10)))
    out.alpha_composite(face, (20, 14))
    gl = Image.new("RGBA", (S, S + 20)); gd = ImageDraw.Draw(gl); c = 20 + face.width // 2
    gd.ellipse([c - R * 0.75, 14 + 10 + R * 0.08, c + R * 0.55, 14 + 10 + R * 0.85], fill=(255, 255, 255, 70))
    out.alpha_composite(gl.filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(max(2, R // 10))))
    return out

def frame(i):
    t = i / FPS
    x = next((y for y in T if y["start"] - 0.2 <= t < y["end"]), T[-1])
    s = x["s"]; tt = t - x["start"]; k = s.get("kind", "challenge")
    im = Image.fromarray(background(t)).convert("RGBA"); ov = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(ov)
    # header rule with orange ticks + brand
    d.line([60, 86, W - 60, 86], fill=(255, 255, 255, 60), width=2)
    d.line([60, 86, 150, 86], fill=ORANGE + (255,), width=4); d.line([W - 150, 86, W - 60, 86], fill=ORANGE + (255,), width=4)
    fb = font("bold", 26); bt = "THE DAILY BRIEF  •  " + cfg.get("date_label", "")
    d.text(((W - fb.getlength(bt)) / 2, 40), bt, font=fb, fill=(220, 230, 235, 170))
    # title lines
    a1 = ease(tt / 0.35); a2 = ease((tt - 0.12) / 0.35)
    if s.get("t1"): ctext(d, s["t1"], 120 + 30 * (1 - a1), 96, WHITE, int(255 * a1))
    if s.get("t2"):
        col = ORANGE if not s.get("t2_dim") else (150, 120, 80)
        ctext(d, s["t2"], 228 + 30 * (1 - a2), 96, col, int(255 * a2))
    cy = s.get("vis_y", 820)
    if s.get("globe"): draw_globe(ov, s["globe"], tt, t); d = ImageDraw.Draw(ov)
    # flags row
    fl = s.get("flags", [])
    if fl:
        n = len(fl); R = s.get("flag_r", 120 if n <= 2 else (95 if n <= 3 else 80)); gap = (W - 120) / n
        for j, (code, lab) in enumerate(fl):
            kk = easeback(min(1, max(0, (tt - 0.25 - j * 0.18) / 0.45)))
            if kk <= 0: continue
            img = badge3d(code, max(6, int(R * kk)))
            cx_ = 60 + gap * (j + 0.5); bob = 6 * math.sin(t * 2.4 + j)
            ov.alpha_composite(img, (int(cx_ - img.width / 2), int(cy - img.height / 2 + bob)))
            if lab and kk > 0.6:
                f = font("bold", 30); lw = f.getlength(lab)
                d.text((cx_ - lw / 2, cy + R + 22), lab, font=f, fill=(255, 255, 255, 230))
    # options
    op = s.get("options")
    if op:
        lock = k == "lock"; n = len(op); gap = (W - 120) / n; oy = s.get("opt_y", 1060)
        for j, o in enumerate(op):
            kk = ease((tt - 0.2 - j * 0.35) / 0.3)
            if kk <= 0: continue
            col = [CYAN, ORANGE, WHITE][j % 3]
            f = font("black", 120); w = f.getlength(o); cx_ = 60 + gap * (j + 0.5)
            d.text((cx_ - w / 2, oy + 30 * (1 - kk)), o, font=f, fill=col + (int(255 * kk),))
            if j < n - 1 and k != "quiz":
                fy = font("bold", 40); d.text((60 + gap * (j + 1) - 18, oy + 50), "ya", font=fy, fill=DIMW + (int(200 * kk),))
    if k in ("lock", "quiz"):
        # countdown ring 3-2-1 after the voice line starts
        t0 = x["voice"] + 0.2; L = 3 if k == "lock" else 5
        rem = max(0, L - int(max(0, tt - t0))); frac = (max(0, tt - t0) % 1) if tt > t0 else 0
        if tt < t0: rem = L
        rx, ry, rr = W / 2, s.get("ring_y", 520), 70
        d.ellipse([rx - rr, ry - rr, rx + rr, ry + rr], outline=(255, 255, 255, 60), width=8)
        d.arc([rx - rr, ry - rr, rx + rr, ry + rr], -90, -90 + 360 * (1 - frac), fill=ORANGE + (255,), width=8)
        fN = font("black", 80); txt = str(rem if rem > 0 else 0); w = fN.getlength(txt)
        d.text((rx - w / 2, ry - 52), txt, font=fN, fill=WHITE + (255,))
    # big number reveal
    nm = s.get("num")
    if nm:
        kk = easeio((tt - 0.3) / 1.0); v = nm["to"] * kk
        txt = nm.get("prefix", "") + (f"{v:.{nm.get('dec', 0)}f}") + nm.get("suffix", "")
        f = font("black", nm.get("size", 300)); w = f.getlength(txt); ny = nm.get("y", 640)
        glow = Image.new("RGBA", (W, H)); gd = ImageDraw.Draw(glow); gd.text(((W - w) / 2, ny), txt, font=f, fill=CYAN + (160,))
        ov.alpha_composite(glow.filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(26)))
        d.text(((W - w) / 2, ny), txt, font=f, fill=(225, 252, 255, 255))
    # emoji row
    row = s.get("row")
    if row:
        n = len(row); gap = (W - 80) / n
        for j, (em, lab) in enumerate(row):
            kk = easeback(min(1, max(0, (tt - 0.3 - j * 0.25) / 0.45)))
            if kk <= 0: continue
            ei = emoji_img(em, max(8, int(150 * kk))); cx_ = 40 + gap * (j + 0.5)
            ov.alpha_composite(ei, (int(cx_ - ei.width / 2), int(cy - ei.height / 2)))
            f = tfont(lab, 40); lw = f.getlength(lab)
            d.text((cx_ - lw / 2, cy + 110), lab, font=f, fill=(255, 255, 255, int(255 * min(1, kk))))
    # captions
    ca = ease((tt - 0.5) / 0.4)
    cap_y = s.get("cap_y", 1330)
    if s.get("cap1"): ctext(d, s["cap1"], cap_y, 56, WHITE, int(255 * ca))
    if s.get("cap2"): ctext(d, s["cap2"], cap_y + 78, 60, CYAN, int(255 * ca))
    if s.get("small"): ctext(d, s["small"], cap_y + 170, 34, DIMW, int(220 * ca))
    # answer card (yesterday's quiz)
    if k == "answer":
        bw, bh = 820, 130; bx, by = (W - bw) / 2, 820
        kk = easeback(min(1, max(0, (tt - 0.3) / 0.45)))
        d.rounded_rectangle([bx, by, bx + bw * kk, by + bh], radius=40, fill=(30, 150, 90, 230), outline=(120, 255, 180, 255), width=4)
        if kk > 0.9: ctext(d, s["answer"], by + 22, 72, WHITE)
    # footer
    ff = font("bold", 28); d.text((50, H - 110), HANDLE, font=ff, fill=(200, 215, 225, 150))
    if cfg.get("footnote"):
        fn_ = font("bold", 24); d.text(((W - fn_.getlength(cfg["footnote"])) / 2, H - 160), cfg["footnote"], font=fn_, fill=(200, 210, 220, 140))
    out = Image.alpha_composite(im, ov).convert("RGB")
    if tt < 0.15 and x is not T[0]:
        a = 1 - tt / 0.15; out = Image.blend(out, Image.new("RGB", (W, H), (4, 12, 18)), a * 0.6)
    return out

if STILLS:
    for j, x in enumerate(T):
        frame(int(min(x["end"] - 0.1, x["start"] + x["voice"] + 0.2) * FPS)).save(f"still_{j:02d}_{x['s'].get('kind','challenge')}.png")
    sys.exit()
n = int(TOTAL * FPS)
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                      "-i", "-", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", "video.mp4"], stdin=subprocess.PIPE)
for fi in range(n): p.stdin.write(np.asarray(frame(fi)).tobytes())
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
