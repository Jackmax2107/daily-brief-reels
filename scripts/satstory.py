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

# ---------------- timeline ----------------
T = []; t = 0.2
for s, a in zip(scenes, parts):
    d = len(a) / SR
    extra = {"quiz": 5.6, "end": 1.2, "brand": 0.3}.get(s.get("kind", "map"), 0.35)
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

def frame(fi):
    t = fi / FPS
    i, x = scene_at(t); s = x["s"]; k = s.get("kind", "map"); tt = t - x["start"]
    # camera: fly from the previous scene's camera during the first 0.9 s
    c1 = cam_of(i); c0 = cam_of(i - 1) if i > 0 else c1
    cam = lerp_cam(c0, c1, tt / 0.9) if c0 != c1 else c1
    hl = dict(s.get("hl", {}))
    prev_hl = T[i - 1]["s"].get("hl", {}) if i > 0 else {}
    hl_amt = 1.0 if hl == prev_hl else ease((tt - 0.3) / 0.6)
    dim = s.get("dim", 0.0)
    if k in ("brand", "quiz", "follow", "end", "answer"): dim = max(dim, 0.75)
    flags = dict(s.get("flags", {})); prev_fl = T[i - 1]["s"].get("flags", {}) if i > 0 else {}
    same = flags == prev_fl
    fl_amt = 1.0 if same else ease((tt - 0.15) / 0.4)
    img = draw_sat(cam, flags, fl_amt, dim, 1.0 if same else (tt - 0.15) / 0.55)
    # arcs (drawn progressively)
    for j, (a, b) in enumerate(s.get("arcs", [])):
        pa = to_px(*a, cam); pb = to_px(*b, cam)
        mid = (pa + pb) / 2 - np.array([0, np.linalg.norm(pb - pa) * 0.25])
        kk = ease((tt - 0.4 - j * 0.12) / 0.8)
        if kk <= 0: continue
        n = 40; ts = np.linspace(0, kk, n)[:, None]
        pts = ((1 - ts) ** 2 * pa + 2 * (1 - ts) * ts * mid + ts ** 2 * pb).astype(np.int32)
        cv2.polylines(img, [pts], False, (190, 220, 255), 3, cv2.LINE_AA)
        cv2.circle(img, tuple(pts[-1]), 7, CREAM, -1, cv2.LINE_AA)
    for (lon, lat, lab) in s.get("pins", []):
        p = to_px(lon, lat, cam).astype(int); kk = ease((tt - 0.5) / 0.5)
        if kk > 0:
            rr = int(10 + 30 * ((t * 1.2) % 1)); al = 1 - ((t * 1.2) % 1)
            ov = img.copy(); cv2.circle(ov, tuple(p), rr, (255, 90, 80), 3, cv2.LINE_AA); img = cv2.addWeighted(ov, al * kk, img, 1 - al * kk, 0)
            cv2.circle(img, tuple(p), 11, (255, 90, 80), -1, cv2.LINE_AA); cv2.circle(img, tuple(p), 11, (255, 255, 255), 2, cv2.LINE_AA)
    # trade/supply routes: glowing dashed curve drawn progressively, with an icon travelling along it
    for j, r in enumerate(s.get("routes", [])):
        pa = to_px(*r["from"], cam); pb = to_px(*r["to"], cam)
        mid = (pa + pb) / 2 + np.array([-(pb - pa)[1], (pb - pa)[0]]) * r.get("bend", 0.18)
        kk = ease((tt - 0.4 - j * 0.15) / 1.0)
        if kk <= 0: continue
        n = 120; ts = np.linspace(0, 1, n)[:, None]
        curve = (1 - ts) ** 2 * pa + 2 * (1 - ts) * ts * mid + ts ** 2 * pb
        col = tuple(r.get("color", (120, 255, 120)))
        m = int(n * kk); glow = np.zeros_like(img)
        cv2.polylines(glow, [curve[:max(2, m)].astype(np.int32)], False, col, 14, cv2.LINE_AA)
        glow = cv2.GaussianBlur(glow, (0, 0), 7); img = cv2.add(img, (glow * 0.8).astype(np.uint8))
        off = int(t * 18) % 12
        for q in range(off // 4, max(2, m) - 1, 3):
            a_, b_ = curve[q].astype(int), curve[min(q + 1, m - 1)].astype(int)
            cv2.line(img, tuple(a_), tuple(b_), (235, 255, 235), 4, cv2.LINE_AA)
        cv2.circle(img, tuple(curve[0].astype(int)), 9, col, -1, cv2.LINE_AA)
        if kk >= 1: cv2.circle(img, tuple(curve[-1].astype(int)), 9, col, -1, cv2.LINE_AA)
    im = Image.fromarray(img).convert("RGBA"); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    # country "flag face" badges: round flag with eyes + name pill, bobbing gently
    for j, b in enumerate(s.get("badges", [])):
        lon, lat, code, lab = b[:4]
        kk = easeback(min(1, max(0, (tt - 0.35 - j * 0.15) / 0.5)))
        if kk <= 0: continue
        p = to_px(lon, lat, cam); R = int(s.get("badge_r", 92) * kk)
        if R < 6: continue
        cx_, cy_ = int(p[0]), int(p[1] + 10 * np.sin(t * 2.4 + j))
        if code.startswith("emo:"):
            cr = Image.new("RGBA", (2 * R, 2 * R), (245, 245, 250, 255)); ei = emoji_img(code[4:], int(R * 1.5))
            cr.alpha_composite(ei, (R - ei.width // 2, R - ei.height // 2 + int(R * 0.15)))
        else:
            fl = flag_img(code); hh_, ww_ = fl.shape[:2]; side = min(hh_, ww_)
            cr = fl[(hh_ - side) // 2:(hh_ + side) // 2, (ww_ - side) // 2:(ww_ + side) // 2]
            cr = Image.fromarray(cv2.resize(cr, (2 * R, 2 * R), interpolation=cv2.INTER_AREA)).convert("RGBA")
        mk = Image.new("L", (2 * R, 2 * R), 0); ImageDraw.Draw(mk).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
        d.ellipse([cx_ - R - 10, cy_ - R - 4, cx_ + R + 10, cy_ + R + 16], fill=(0, 0, 0, 90))
        ov.paste(cr, (cx_ - R, cy_ - R), mk)
        d.ellipse([cx_ - R, cy_ - R, cx_ + R, cy_ + R], outline=(255, 255, 255, 255), width=6)
        # eyes (blink every few seconds), looking toward the route's far end if any
        blink = ((t + j * 0.7) % 3.2) < 0.12
        er = R * 0.2; ex = R * 0.32; ey = cy_ - R * 0.12
        look = np.array(b[4]) if len(b) > 4 else np.array([0.0, 0.0])
        for sx in (-1, 1):
            exx = cx_ + sx * ex
            if blink: d.line([exx - er, ey, exx + er, ey], fill=(20, 20, 20, 255), width=6); continue
            d.ellipse([exx - er, ey - er * 1.2, exx + er, ey + er * 1.2], fill=(255, 255, 255, 255), outline=(20, 20, 20, 255), width=4)
            pr = er * 0.5; px_ = exx + look[0] * er * 0.4; py_ = ey + look[1] * er * 0.4
            d.ellipse([px_ - pr, py_ - pr, px_ + pr, py_ + pr], fill=(15, 15, 15, 255))
            d.ellipse([px_ - pr * 0.35 + pr * 0.3, py_ - pr * 0.6, px_ + pr * 0.35 + pr * 0.3, py_ - pr * 0.0], fill=(255, 255, 255, 255))
        say = s.get("say")
        if say and say.get("who", 0) == j and tt > 0.25:
            sk = easeback(min(1, (tt - 0.25) / 0.35)); txt = say["text"]
            fS = font("hib" if isdeva(txt) else "bold", s.get("say_size", 50)); lines = txt.split("\n")
            bw = max(fS.getlength(l.replace("*", "")) for l in lines) + 70; bh = 66 * len(lines) + 44
            bx = min(max(30, cx_ - bw / 2 + say.get("dx", 0)), W - 30 - bw); by = max(10, cy_ - R - 50 - bh + say.get("dy", 0))
            bub = Image.new("RGBA", (int(bw) + 20, int(bh) + 60)); bd = ImageDraw.Draw(bub)
            bd.rounded_rectangle([0, 0, bw, bh], radius=34, fill=(255, 255, 255, 250), outline=(20, 20, 20, 255), width=5)
            tx = min(max(40, cx_ - bx), bw - 40)
            bd.polygon([(tx - 26, bh - 4), (tx + 26, bh - 4), (tx, bh + 46)], fill=(255, 255, 255, 250), outline=(20, 20, 20, 255))
            bd.rectangle([tx - 22, bh - 8, tx + 22, bh - 2], fill=(255, 255, 255, 250))
            for li, l in enumerate(lines):
                xx = 35
                for wi, w_ in enumerate(l.split(" ")):
                    hot = w_.startswith("*") and w_.endswith("*"); w2 = w_.strip("*") + " "
                    bd.text((xx, 18 + li * 66), w2, font=fS, fill=(215, 30, 30, 255) if hot else (15, 15, 15, 255)); xx += fS.getlength(w2)
            if sk < 1: bub = bub.resize((max(1, int(bub.width * sk)), max(1, int(bub.height * sk))))
            ov.alpha_composite(bub, (int(bx + (bw * (1 - sk)) / 2), int(by + (bh * (1 - sk)))))
        if lab:
            fL = font("bold", 30); lw = fL.getlength(lab) + 34; ly = cy_ + R + 14
            d.rounded_rectangle([cx_ - lw / 2, ly, cx_ + lw / 2, ly + 46], radius=23, fill=(10, 14, 30, 230), outline=(255, 255, 255, 140), width=2)
            d.text((cx_ - lw / 2 + 17, ly + 6), lab, font=fL, fill=(255, 255, 255, 255))
    # moving icons on routes (after the line has drawn)
    for j, r in enumerate(s.get("routes", [])):
        if not r.get("icon"): continue
        kk = (tt - 1.4 - j * 0.15) / 2.6
        if kk <= 0: continue
        u = kk % 1.0
        pa = to_px(*r["from"], cam); pb = to_px(*r["to"], cam)
        mid = (pa + pb) / 2 + np.array([-(pb - pa)[1], (pb - pa)[0]]) * r.get("bend", 0.18)
        q = (1 - u) ** 2 * pa + 2 * (1 - u) * u * mid + u ** 2 * pb
        ic = emoji_img(r["icon"], r.get("icon_size", 86))
        ov.paste(ic, (int(q[0] - ic.width / 2), int(q[1] - ic.height / 2)), ic)
    prog = min(1.0, max(0.0, (tt - 0.15) / max(0.6, x["voice"] * 0.75)))
    for (lon, lat, lab) in s.get("pins", []):
        p = to_px(lon, lat, cam); kk = ease((tt - 0.7) / 0.5)
        if kk > 0 and lab:
            f = font("hi" if isdeva(lab) else "bold", 40); w = f.getlength(lab) + 40
            bx = min(max(p[0] - w / 2, 30), W - w - 30); by = p[1] + 34
            d.rounded_rectangle([bx, by, bx + w, by + 64], radius=32, fill=(10, 20, 60, int(220 * kk)), outline=CREAM + (int(255 * kk),), width=2)
            d.text((bx + 20, by + 8), lab, font=f, fill=WHITE + (int(255 * kk),))

    if k == "brand":
        e = ease(tt / 0.5); sc = 1.25 - 0.25 * e
        fb = font("black", int(118 * sc)); txt = "THE DAILY BRIEF"
        d.text(((W - fb.getlength(txt)) / 2, 830 - 30 * (sc - 1)), txt, font=fb, fill=WHITE + (int(255 * e),))
        bw = int(120 * ease(tt / 0.7))
        for j, c in enumerate([(255, 153, 51), (255, 255, 255), (19, 136, 8)]):
            cx = W / 2 + (j - 1) * 140; d.rectangle([cx - bw / 2, 770, cx + bw / 2, 782], fill=c + (int(255 * e),))
        live = "LIVE"; fL = font("bold", 34); lw = fL.getlength(live) + 70; bl = 255 if int(t * 2) % 2 == 0 else 120
        d.rounded_rectangle([W / 2 - lw / 2, 680, W / 2 + lw / 2, 736], radius=28, fill=RED + (int(255 * e),))
        d.ellipse([W / 2 - lw / 2 + 20, 700, W / 2 - lw / 2 + 36, 716], fill=(255, 255, 255, bl))
        d.text((W / 2 - lw / 2 + 48, 688), live, font=fL, fill=WHITE + (int(255 * e),))
        draw_lines(d, s.get("text", []), 990, 58, ease((tt - 0.3) / 0.6))
    elif k == "answer":
        e = ease(tt / 0.4)
        fh = font("hib", 60); h1 = "पिछले सवाल का जवाब"; d.text(((W - fh.getlength(h1)) / 2, 560), h1, font=fh, fill=(120, 230, 150, int(255 * e)))
        draw_lines(d, [s["q"]], 680, 46, e)
        a2 = ease((tt - 0.5) / 0.4); bw2 = 820; bx = (W - bw2) / 2
        d.rounded_rectangle([bx, 820, bx + bw2, 940], radius=60, fill=(20, 90, 50, int(235 * a2)), outline=(120, 230, 150, int(255 * a2)), width=4)
        d.ellipse([bx + 30, 845, bx + 100, 915], fill=(120, 230, 150, int(255 * a2)))
        d.line([(bx + 48, 880), (bx + 62, 896), (bx + 86, 862)], fill=(10, 40, 20, int(255 * a2)), width=8)
        fa = font("hib", 62); d.text((bx + 130, 840), s["answer"], font=fa, fill=WHITE + (int(255 * a2),))
        if s.get("note"): draw_lines(d, [s["note"]], 990, 40, ease((tt - 0.9) / 0.5))
    elif k == "quiz":
        e = ease(tt / 0.4)
        fh = font("hib", 70); h1 = "आज का सवाल"; d.text(((W - fh.getlength(h1)) / 2, 380), h1, font=fh, fill=GOLD + (int(255 * e),))
        y = draw_lines(d, s["q_lines"], 500, 52, e) + 30
        letters = "ABCD"
        for j, o in enumerate(s["options"]):
            a2 = ease((tt - 0.4 - j * 0.25) / 0.35)
            if a2 <= 0: continue
            by = y + j * 130; bx = 140
            d.rounded_rectangle([bx, by, W - bx, by + 104], radius=52, fill=(255, 255, 255, int(28 * a2)), outline=(200, 215, 255, int(170 * a2)), width=2)
            d.ellipse([bx + 22, by + 20, bx + 86, by + 84], fill=GOLD + (int(255 * a2),))
            fl = font("bold", 36); d.text((bx + 54 - fl.getlength(letters[j]) / 2, by + 30), letters[j], font=fl, fill=(20, 30, 80, int(255 * a2)))
            d.text((bx + 116, by + 22 if not isdeva(o) else by + 18), o, font=font("hi" if isdeva(o) else "light", 50), fill=WHITE + (int(255 * a2),))
        cy = y + 4 * 130 + 110; left = max(0, 5 - int(max(0, tt - x["voice"] - 0.3))); frac = min(1, max(0, (tt - x["voice"] - 0.3) / 5))
        if tt > x["voice"]:
            d.ellipse([W / 2 - 70, cy - 70, W / 2 + 70, cy + 70], outline=(80, 100, 170, 255), width=8)
            d.arc([W / 2 - 70, cy - 70, W / 2 + 70, cy + 70], -90, -90 + 360 * frac, fill=GOLD + (255,), width=8)
            fc = font("thin", 84); d.text((W / 2 - fc.getlength(str(left)) / 2, cy - 54), str(left), font=fc, fill=WHITE)
            draw_lines(d, ["जवाब *कमेंट* में दें"], cy + 110, 46, 1)
    elif k == "follow":
        e = ease(tt / 0.4)
        draw_lines(d, s.get("text", []), 700, 64, ease((tt - 0.1) / 0.9))
        fb = font("bold", 44); lab = "Follow " + HANDLE; bw2 = fb.getlength(lab) + 90
        a2 = ease((tt - 0.8) / 0.4); bx = (W - bw2) / 2
        d.rounded_rectangle([bx, 1060, bx + bw2, 1160], radius=50, fill=GOLD + (int(255 * a2),))
        d.text((bx + 45, 1082), lab, font=fb, fill=(20, 30, 80, int(255 * a2)))
    elif k == "end":
        e = ease(tt / 0.5)
        yb = draw_lines(d, s.get("text", ["मिलते हैं *कल!*"]), 600, 86, e) + 30
        fb = font("black", 70); txt = "THE DAILY BRIEF"; d.text(((W - fb.getlength(txt)) / 2, yb), txt, font=fb, fill=WHITE + (int(255 * e),))
        draw_lines(d, [s.get("sub", "रोज़ 1 PM और 7:30 PM")], yb + 110, 42, e)
        nx = s.get("next")
        if nx:
            a2 = ease((tt - 0.6) / 0.4); bx = 120; by = yb + 220 + int(30 * (1 - a2))
            d.rounded_rectangle([bx, by, W - bx, by + 210], radius=36, fill=(10, 20, 70, int(220 * a2)), outline=GOLD + (int(255 * a2),), width=3)
            fl = font("hi", 38); d.text(((W - fl.getlength(nx["label"])) / 2, by + 24), nx["label"], font=fl, fill=GOLD + (int(255 * a2),))
            draw_lines(d, [nx["topic"]], by + 90, 54, a2)
        if TOTAL - t < 0.7: d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * (1 - (TOTAL - t) / 0.7))))
    else:
        ty = s.get("text_y", 300)
        if s.get("text"): draw_lines(d, s["text"], ty, s.get("text_size", 76), prog)
        nm = s.get("num")
        if nm:
            kk = ease((tt - 0.25) / 1.1); v = nm.get("from", 0) + (nm["to"] - nm.get("from", 0)) * kk
            big = nm.get("prefix", "") + fmt(v, nm.get("dec", 0)) + nm.get("suffix", "")
            fbig = font("thin", nm.get("size", 300)); y0 = nm.get("y", 820)
            d.text(((W - fbig.getlength(big)) / 2, y0), big, font=fbig, fill=CREAM + (int(255 * min(1, kk * 3)),))
            if nm.get("label"): draw_lines(d, [nm["label"]], y0 + int(nm.get("size", 300) * 1.12), 56, ease((tt - 0.6) / 0.5))
        bars = s.get("bars")
        if bars:
            base = s.get("bar_base", 1380); top = s.get("bar_top", 720); n = len(bars); bw = 170; gap = (W - 160 - n * bw) / max(1, n - 1)
            mx = max(b[1] for b in bars)
            cv = (255, 255, 255, 120); d.line([(70, base), (W - 70, base)], fill=cv, width=2)
            for j, (lab, val, col) in enumerate(bars):
                kk = ease((tt - 0.3 - j * 0.25) / 0.9)
                hgt = (base - top) * (val / mx) * kk; bx = 80 + j * (bw + gap)
                cc = COL.get(col, WHITE)
                d.rounded_rectangle([bx, base - hgt, bx + bw, base], radius=22, fill=cc + (235,))
                if kk > 0.05:
                    vt = fmt(val * kk, 1 if val < 10 else 0) + " " + s.get("bar_unit", "")
                    fv = font("light", 50); d.text((bx + bw / 2 - fv.getlength(vt) / 2, base - hgt - 70), vt, font=fv, fill=WHITE + (int(255 * kk),))
                    fl = word_font(lab, col == "gold", 46)
                    d.text((bx + bw / 2 - fl.getlength(lab) / 2, base + 24), lab, font=fl, fill=(GOLD if col == "gold" else WHITE) + (int(255 * kk),))
        chips = s.get("chips")
        if chips:
            cy = s.get("chips_y", 1000); fcp = font("bold", 42); rows = []; row = []; rw = 0
            for c in chips:
                w = (font("hib", 42) if isdeva(c) else fcp).getlength(c) + 70
                if rw + w > W - 160 and row: rows.append(row); row = []; rw = 0
                row.append((c, w)); rw += w + 24
            if row: rows.append(row)
            idx = 0
            for ri, row in enumerate(rows):
                tw = sum(w for _, w in row) + 24 * (len(row) - 1); x0 = (W - tw) / 2
                for c, w in row:
                    kk = ease((tt - 0.4 - idx * 0.22) / 0.35); idx += 1
                    if kk > 0:
                        yy0 = cy + ri * 110 + int(30 * (1 - kk))
                        d.rounded_rectangle([x0, yy0, x0 + w, yy0 + 84], radius=42, fill=(255, 255, 255, int(30 * kk)), outline=CREAM + (int(220 * kk),), width=2)
                        d.text((x0 + 35, yy0 + 14), c, font=font("hib", 42) if isdeva(c) else fcp, fill=WHITE + (int(255 * kk),))
                    x0 += w + 24
    if s.get("tag"):
        e = ease(tt / 0.3); fL = font("bold", 30); lab = "THE DAILY BRIEF"; lw = fL.getlength(lab) + 150
        x0 = (W - lw) / 2; y0 = 110
        d.rounded_rectangle([x0, y0, x0 + lw, y0 + 58], radius=29, fill=(10, 14, 30, int(210 * e)), outline=(255, 255, 255, int(90 * e)), width=2)
        d.rounded_rectangle([x0 + 10, y0 + 9, x0 + 104, y0 + 49], radius=20, fill=RED + (int(255 * e),))
        bl = 255 if int(t * 2) % 2 == 0 else 110
        d.ellipse([x0 + 22, y0 + 22, x0 + 36, y0 + 36], fill=(255, 255, 255, int(bl * e)))
        d.text((x0 + 42, y0 + 13), "LIVE", font=font("bold", 26), fill=WHITE + (int(255 * e),))
        d.text((x0 + 120, y0 + 12), lab, font=fL, fill=WHITE + (int(255 * e),))
    ch = s.get("chapter")
    if ch:
        cur, tot = [int(v) for v in ch.split("/")]; LIME = (205, 255, 60)
        x0 = 80; segw = (W - 160 - (tot - 1) * 12) / tot; y0 = 112
        for j in range(tot):
            xs = x0 + j * (segw + 12)
            fill = 1.0 if j < cur - 1 else (min(1, tt / 0.6) if j == cur - 1 else 0)
            d.rounded_rectangle([xs, y0, xs + segw, y0 + 10], radius=5, fill=(255, 255, 255, 70))
            if fill > 0: d.rounded_rectangle([xs, y0, xs + segw * fill, y0 + 10], radius=5, fill=LIME + (255,))
        lab = f"{cur:02d} / {tot:02d}"; fL = font("bold", 30)
        d.text((x0, y0 + 22), lab, font=fL, fill=LIME + (255,))
        if s.get("chapter_name"):
            nm = s["chapter_name"]; fN = font("bold", 30)
            d.text((W - 80 - fN.getlength(nm), y0 + 22), nm, font=fN, fill=(255, 255, 255, 200))
    if s.get("rehook"):
        kk = ease((tt - 0.05) / 0.35); rh = s["rehook"]; fR = font("hib" if isdeva(rh) else "black", 70)
        rw = fR.getlength(rh) + 60; rx = (W - rw) / 2; ry = 1260
        d.rounded_rectangle([rx, ry, rx + rw, ry + 104], radius=52, fill=(205, 255, 60, int(240 * kk)))
        d.text((rx + 30, ry + 8), rh, font=fR, fill=(15, 15, 15, int(255 * kk)))
    em = s.get("emoji")
    if em:
        kk = easeback((tt - 0.35) / 0.5)
        if kk > 0.02:
            ex, ey = s.get("emoji_xy", [W / 2, 820]); sz = s.get("emoji_size", 330)
            ei = emoji_img(em, sz); bob = int(8 * math.sin(t * 3))
            e2 = ei.resize((max(1, int(ei.width * kk)), max(1, int(ei.height * kk))))
            ov.alpha_composite(e2, (int(ex - e2.width / 2), int(ey - e2.height / 2 + bob)))
    big = s.get("big")
    if big:
        kk = easeback((tt - 0.2) / 0.45); al = int(255 * min(1, max(0, (tt - 0.2) / 0.2)))
        if al > 0:
            sz0 = s.get("big_size", 150); y = s.get("big_y", 1180)
            for line in (big if isinstance(big, list) else [big]):
                fb = font("hib" if isdeva(line) else "black", int(sz0 * (0.7 + 0.3 * kk)))
                wl = fb.getlength(line)
                if wl > W - 80: fb = font("hib" if isdeva(line) else "black", int(sz0 * (0.7 + 0.3 * kk) * (W - 80) / wl)); wl = fb.getlength(line)
                d.text(((W - wl) / 2 + 8, y + 12), line, font=fb, fill=(0, 0, 0, int(al * 0.6)), stroke_width=14, stroke_fill=(0, 0, 0, int(al * 0.6)))
                d.text(((W - wl) / 2, y), line, font=fb, fill=(255, 255, 255, al), stroke_width=12, stroke_fill=(10, 10, 10, al))
                y += int(sz0 * 1.12)
    # footer
    ff = font("bold", 30); d.text((50, H - 120), HANDLE, font=ff, fill=(200, 210, 240, 150))
    if cfg.get("footnote"):
        fn_ = font("bold", 26); ftx = cfg["footnote"]; d.text(((W - fn_.getlength(ftx)) / 2, H - 170), ftx, font=fn_, fill=(220, 225, 240, 170))
    dl = cfg.get("date_label", ""); d.text((W - 50 - ff.getlength(dl), H - 120), dl, font=ff, fill=(200, 210, 240, 150))
    # fade between scenes
    out = Image.alpha_composite(im, ov).convert("RGB")
    if tt < 0.18 and i > 0:
        a = 1 - tt / 0.18; out = Image.blend(out, Image.new("RGB", (W, H), (8, 16, 60)), a * 0.5)
    return out

if STILLS:
    for j, x in enumerate(T):
        frame(int(min(x["end"] - 0.1, x["start"] + x["voice"] + 0.2) * FPS)).save(f"still_{j:02d}_{x['s'].get('kind','map')}.png")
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
