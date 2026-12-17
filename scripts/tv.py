"""The Daily Brief — TV news-show style reel (demo).

python3 scripts/tv.py WORKDIR stories/YYYY-MM-DD.json [stills]

Studio set with a glowing video wall (animated map + key number), an original animated anchor
(lip-sync from the voice track, blinking, head movement), lower-third headline, scrolling ticker,
channel bug, LIVE badge, TV switch-on / switch-off.
"""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mapviz import MapScene, panel_mask

W, H, FPS = 1080, 1920, 30
F = "/usr/share/fonts/opentype/inter/"
def font(n, s): return ImageFont.truetype(F + n, s)
WHITE, GREY = (245, 247, 252), (170, 180, 205)
SAFFRON, TEAL, RED, NAVY = (255, 153, 51), (38, 214, 196), (230, 40, 60), (10, 16, 40)

cfg = json.load(open(os.path.abspath(sys.argv[2])))
OUT = os.path.abspath(cfg["output"])
HANDLE = cfg.get("handle", "@thedailybrief.ayush")
STORIES = cfg["stories"]
HI = cfg.get("lang") == "hi"
GENDER = cfg.get("anchor", "female")
HFONT = os.path.join(HERE, "fonts", "Hind-700.ttf")
def tfont(n, s):  # text font: Hindi-capable when lang=hi
    return ImageFont.truetype(HFONT, s, layout_engine=ImageFont.Layout.RAQM) if HI else font(n, s)
UI = dict(breaking="ब्रेकिंग · " if HI else "BREAKING · ", news="ख़बरें" if HI else "NEWS",
          bye="कल फिर मिलेंगे" if HI else "SEE YOU TOMORROW", follow="फ़ॉलो करें" if HI else "Follow",
          more="और ख़बरें" if HI else "more", live="LIVE")
N = len(STORIES)
work = sys.argv[1]; os.makedirs(work, exist_ok=True); os.chdir(work)
STILLS = len(sys.argv) > 3 and sys.argv[3] == "stills"

# ---------------- voice ----------------
from kokoro_onnx import Kokoro
KD = os.environ.get("KOKORO_DIR", "/home/claude/tts")
K = Kokoro(f"{KD}/kokoro.onnx", f"{KD}/voices.bin")
SR = 24000
PIPER_HI = os.environ.get("PIPER_HI", "/home/claude/hitts/vits-piper-hi_IN-pratham-medium/hi_IN-pratham-medium.onnx")
_PV = None
def tts_hi(text):
    """Natural male Hindi voice (Piper 'pratham', trained on Indian speakers), resampled to SR."""
    global _PV
    import wave, io
    from piper import PiperVoice, SynthesisConfig
    if _PV is None:
        _PV = PiperVoice.load(PIPER_HI, config_path=PIPER_HI + ".json")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        _PV.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=0.92))
    buf.seek(0)
    with wave.open(buf, "rb") as wf:
        sr0 = wf.getframerate(); x = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    from scipy.signal import resample_poly
    from math import gcd
    g = gcd(SR, sr0); a = resample_poly(x, SR // g, sr0 // g).astype(np.float32)
    nz = np.where(np.abs(a) > 0.01)[0]
    return a[max(nz[0] - 150, 0): nz[-1] + 600]

def tts(text):
    if HI:
        return tts_hi(text)
    a, sr = K.create(text, voice=("hm_omega" if HI else ("am_michael" if GENDER == "male" else "af_heart")),
                     speed=(1.22 if HI else 1.2), lang=("hi" if HI else "en-us"))
    a = np.asarray(a, np.float32); nz = np.where(np.abs(a) > 0.01)[0]
    return a[max(nz[0] - 150, 0): nz[-1] + 600]
def gap(s): return np.zeros(int(s * SR), np.float32)

scenes = []  # dicts: name, audio, timing info
a = tts(cfg.get("intro_spoken") or f"Good evening. This is The Daily Brief for {cfg['date_spoken']}. Here are today's top stories.")
scenes.append(dict(name="intro", audio=np.concatenate([gap(1.3), a, gap(0.4)])))
for i, st in enumerate(STORIES):
    h = tts(st["spoken"]); d = tts(st.get("detail_spoken") or st.get("detail", "")) if st.get("detail") else np.zeros(0, np.float32)
    lead = 0.5
    parts = [gap(lead), h]; head = len(h) / SR
    det_start = lead + head + 0.3
    if len(d): parts += [gap(0.3), d]
    parts.append(gap(0.5))
    au = np.concatenate(parts)
    scenes.append(dict(name=f"s{i:02d}", idx=i, audio=au, head_start=lead, head=head,
                       det_start=det_start, det=len(d) / SR, reveal=det_start + len(d) / SR * 0.35))
a = tts(cfg.get("outro_spoken") or "That's the brief for today. Send this to someone who missed the news, and follow for tomorrow's update. Good night.")
scenes.append(dict(name="outro", audio=np.concatenate([gap(0.3), a, gap(1.6)])))
for sc in scenes:
    sc["dur"] = round(len(sc["audio"]) / SR * FPS) / FPS
    n = int(round(sc["dur"] * SR)); au = np.zeros(n, np.float32); au[:min(n, len(sc["audio"]))] = sc["audio"][:n]
    sc["audio"] = au
    # lip-sync envelope per video frame
    hop = SR // FPS; fr = int(sc["dur"] * FPS)
    env = np.array([np.sqrt(np.mean(au[k * hop:(k + 1) * hop] ** 2) + 1e-9) for k in range(fr)])
    env = np.clip(env / (np.percentile(env[env > 1e-3], 90) if (env > 1e-3).any() else 1), 0, 1.2)
    sc["env"] = np.convolve(env, [0.25, 0.5, 0.25], mode="same")
    sf.write(f"{sc['name']}.wav", au, SR)
TOTAL = sum(sc["dur"] for sc in scenes)
print("total", round(TOTAL, 2))

# ---------------- helpers ----------------
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def layout(text, fnt, width, lh):
    out, x, y = [], 0, 0
    for w in text.split():
        wl = fnt.getlength(w)
        if x > 0 and x + wl > width: x, y = 0, y + lh
        out.append((w, x, y)); x += wl + fnt.getlength(" ")
    return out, y + lh

# ---------------- static studio set ----------------
WALL = (40, 230, 1000, 560)   # x, y, w, h of the video wall
def make_studio():
    g = np.linspace(0, 1, H)[:, None]
    top, bot = np.array([6, 10, 30]), np.array([14, 24, 64])
    bg = (top * (1 - g) + bot * g)[:, None, :].repeat(W, 1)
    im = Image.fromarray(bg.astype(np.uint8)).convert("RGB")
    lay = Image.new("RGB", (W // 4, H // 4)); d = ImageDraw.Draw(lay)
    for cx, cy, r, c in [(40, 80, 60, (40, 60, 140)), (230, 120, 70, (60, 30, 110)), (135, 330, 90, (20, 70, 120))]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)
    lay = lay.filter(ImageFilter.GaussianBlur(30)).resize((W, H))
    im = Image.fromarray(np.clip(np.asarray(im, np.int16) + np.asarray(lay, np.int16), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im, "RGBA")
    # back wall panels & light strips
    for k in range(7):
        x = 60 + k * 160
        d.rectangle([x, 820, x + 6, 1330], fill=(70, 110, 220, 70))
    d.rectangle([0, 1325, W, 1335], fill=(255, 153, 51, 90))
    # floor
    d.rectangle([0, 1340, W, H], fill=(8, 12, 32, 255))
    for k in range(12):
        d.line([(W / 2, 1340), (-400 + k * 170, H)], fill=(40, 60, 120, 60), width=2)
    # wall frame glow
    x, y, w, h = WALL
    for k in range(10, 0, -2):
        d.rounded_rectangle([x - k, y - k, x + w + k, y + h + k], radius=30 + k, outline=(60, 120, 255, 14), width=2)
    return im
STUDIO = make_studio()

def make_desk():
    im = Image.new("RGBA", (W, 300), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.polygon([(90, 30), (990, 30), (1040, 300), (40, 300)], fill=(18, 26, 60, 255))
    d.rectangle([90, 18, 990, 40], fill=(225, 232, 245, 255))
    d.rectangle([90, 40, 990, 46], fill=SAFFRON + (255,))
    f = font("InterDisplay-Black.otf", 44)
    t = "THE DAILY BRIEF"; d.text(((W - f.getlength(t)) / 2, 58), t, font=f, fill=(235, 240, 250, 255))
    for j, c in enumerate([SAFFRON, WHITE, (19, 136, 8)]):
        d.rectangle([W / 2 - 60 + j * 42, 120, W / 2 - 24 + j * 42, 128], fill=c + (255,))
    return im
DESK = make_desk(); DESK_Y = 1300

# ---------------- anchor (original character) ----------------
SKIN, SKIN_D = (196, 140, 104), (170, 116, 84)
HAIR = (34, 24, 22)
BLAZER, BLAZER_D = (24, 46, 110), (16, 32, 82)
def draw_anchor(im, t, mouth, talk, blink, turn):
    S = 2  # supersample
    cw, ch = 560, 560
    lay = Image.new("RGBA", (cw * S, ch * S), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    def P(x, y): return (x * S, y * S)
    def E(x0, y0, x1, y1, **k): d.ellipse([x0 * S, y0 * S, x1 * S, y1 * S], **k)
    cx = 280 + turn * 6; hy = 150 + talk * 3 * np.sin(t * 7)
    # hair back (bob)
    E(cx - 112, hy - 120, cx + 112, hy + 110, fill=HAIR)
    d.rectangle([(cx - 112) * S, hy * S, (cx + 112) * S, (hy + 95) * S], fill=HAIR)
    # body / blazer
    d.polygon([P(70, 560), P(110, 330), P(200, 285), P(360, 285), P(450, 330), P(490, 560)], fill=BLAZER)
    d.polygon([P(230, 290), P(280, 400), P(330, 290)], fill=(240, 240, 246))       # shirt
    d.polygon([P(200, 285), P(280, 420), P(250, 470), P(185, 300)], fill=BLAZER_D)  # lapels
    d.polygon([P(360, 285), P(280, 420), P(310, 470), P(375, 300)], fill=BLAZER_D)
    E(300, 330, 322, 352, fill=SAFFRON)                                            # pin
    # neck
    d.rectangle([(cx - 30) * S, (hy + 70) * S, (cx + 30) * S, 300 * S], fill=SKIN_D)
    # face
    E(cx - 88, hy - 100, cx + 88, hy + 110, fill=SKIN)
    E(cx - 98, hy - 10, cx - 78, hy + 30, fill=SKIN_D); E(cx + 78, hy - 10, cx + 98, hy + 30, fill=SKIN_D)  # ears
    E(cx - 96, hy + 18, cx - 86, hy + 30, fill=(240, 200, 90)); E(cx + 86, hy + 18, cx + 96, hy + 30, fill=(240, 200, 90))
    # hair fringe
    d.chord([(cx - 100) * S, (hy - 125) * S, (cx + 100) * S, (hy + 40) * S], 180, 360, fill=HAIR)
    d.polygon([P(cx - 100, hy - 40), P(cx - 40, hy - 70), P(cx - 92, hy + 20)], fill=HAIR)
    # eyes
    ex = 36; ey = hy - 5 + turn * 0
    for sx in (-1, 1):
        x = cx + sx * ex + turn * 3
        if blink:
            d.line([P(x - 16, ey), P(x + 16, ey)], fill=(40, 26, 22), width=4 * S)
        else:
            E(x - 17, ey - 11, x + 17, ey + 11, fill=(250, 250, 252))
            E(x - 9 + turn * 4, ey - 9, x + 9 + turn * 4, ey + 9, fill=(52, 34, 26))
            E(x - 3 + turn * 4, ey - 5, x + 2 + turn * 4, ey - 1, fill=(255, 255, 255))
        d.line([P(x - 20, ey - 26 - talk * 2), P(x + 18, ey - 29 - talk * 2)], fill=HAIR, width=5 * S)   # brows
    # nose
    d.line([P(cx + turn * 2, hy + 10), P(cx - 6 + turn * 2, hy + 38), P(cx + 6, hy + 40)], fill=SKIN_D, width=3 * S)
    # mouth (lip-sync)
    mo = 4 + 22 * mouth
    my = hy + 62
    E(cx - 26, my - 6, cx + 26, my + mo, fill=(120, 40, 50))
    if mouth > 0.25:
        d.rectangle([(cx - 18) * S, (my - 3) * S, (cx + 18) * S, (my + 3) * S], fill=(245, 245, 245))
    d.arc([(cx - 28) * S, (my - 10) * S, (cx + 28) * S, (my + 6) * S], 200, 340, fill=(160, 70, 80), width=3 * S)
    lay = lay.resize((cw, ch), Image.LANCZOS)
    im.paste(lay, (W // 2 - cw // 2, DESK_Y + 30 - ch), lay)


# ---------------- robot anchor ("Brief-Bot") ----------------
RC, RS = 600, 2          # canvas size, supersample
CYAN = (60, 230, 255)

def _grad_fill(size, top, bot):
    g = np.linspace(0, 1, size[1])[:, None, None]
    arr = (np.array(top) * (1 - g) + np.array(bot) * g).repeat(size[0], 1)
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")

def _shape(lay, box, radius, top, bot, outline=None, ow=0):
    x0, y0, x1, y1 = [int(v * RS) for v in box]
    m = Image.new("L", lay.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([x0, y0, x1, y1], radius=int(radius * RS), fill=255)
    g = _grad_fill(lay.size, top, bot)
    lay.paste(g, (0, 0), m)
    if outline:
        ImageDraw.Draw(lay).rounded_rectangle([x0, y0, x1, y1], radius=int(radius * RS), outline=outline, width=ow * RS)

def make_robot_static():
    lay = Image.new("RGBA", (RC * RS, RC * RS), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    # body / shoulders (glossy white shell with navy chest panel)
    _shape(lay, (95, 395, 505, 640), 90, (246, 248, 255), (170, 182, 210))
    _shape(lay, (205, 410, 395, 640), 40, (30, 50, 110), (14, 24, 60))
    d.polygon([(300 * RS, 425 * RS), (282 * RS, 455 * RS), (300 * RS, 560 * RS), (318 * RS, 455 * RS)], fill=SAFFRON + (255,))  # tie
    # neck
    _shape(lay, (262, 350, 338, 410), 14, (120, 130, 160), (80, 90, 120))
    # ears
    for cx in (122, 478):
        _shape(lay, (cx - 30, 200, cx + 30, 300), 30, (235, 240, 252), (160, 170, 200))
    # head shell
    _shape(lay, (140, 100, 460, 370), 110, (255, 255, 255), (178, 190, 218))
    # highlight on the shell
    hl = Image.new("L", lay.size, 0)
    ImageDraw.Draw(hl).ellipse([180 * RS, 112 * RS, 330 * RS, 160 * RS], fill=90)
    lay.paste(Image.new("RGBA", lay.size, (255, 255, 255, 255)), (0, 0), hl.filter(ImageFilter.GaussianBlur(10 * RS)))
    # visor (face screen)
    _shape(lay, (172, 150, 428, 340), 80, (14, 22, 52), (4, 8, 22), outline=(70, 90, 140, 255), ow=3)
    # antenna stem
    d.rounded_rectangle([294 * RS, 52 * RS, 306 * RS, 104 * RS], radius=6 * RS, fill=(150, 160, 190, 255))
    return lay

ROBOT = make_robot_static()

def draw_anchor(im, t, mouth, talk, blink, turn):
    lay = ROBOT.copy(); d = ImageDraw.Draw(lay)
    def S(v): return int(v * RS)
    glow = Image.new("RGBA", lay.size, (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    # antenna orb (pulses)
    pr = 16 + 3 * np.sin(t * 4)
    for dd in (g, d):
        dd.ellipse([S(300 - pr), S(44 - pr), S(300 + pr), S(44 + pr)], fill=SAFFRON + (255,))
    # ear rings (rotating light)
    for cx in (122, 478):
        a0 = (t * 160) % 360
        d.arc([S(cx - 22), S(228), S(cx + 22), S(272)], a0, a0 + 220, fill=CYAN + (255,), width=S(5))
    # eyes: blink, smile when not talking, look direction
    ox = turn * 10
    happy = (t % 6) > 4.6 and mouth < 0.15
    for ex in (245, 355):
        x = ex + ox
        if blink:
            for dd in (g, d):
                dd.rounded_rectangle([S(x - 30), S(214), S(x + 30), S(222)], radius=S(4), fill=CYAN + (255,))
        elif happy:
            for dd in (g, d):
                dd.arc([S(x - 28), S(200), S(x + 28), S(250)], 200, 340, fill=CYAN + (255,), width=S(9))
        else:
            for dd in (g, d):
                dd.rounded_rectangle([S(x - 22), S(188), S(x + 22), S(248)], radius=S(20), fill=CYAN + (255,))
            d.ellipse([S(x - 8 + ox * 0.3), S(198), S(x + 6 + ox * 0.3), S(212)], fill=(230, 255, 255, 255))
    # cheeks
    for ex in (215, 385):
        d.ellipse([S(ex - 18), S(262), S(ex + 18), S(276)], fill=(255, 120, 150, 90))
    # mouth: equaliser bars driven by the voice
    nb = 9; bw = 12; gapw = 6; total = nb * bw + (nb - 1) * gapw; x0 = 300 - total / 2
    for k in range(nb):
        shape_k = 0.45 + 0.55 * np.sin(np.pi * (k + 0.5) / nb)
        jitter = 0.65 + 0.35 * np.sin(t * 23 + k * 1.7) * np.sin(t * 11 + k)
        hgt = 6 + 58 * mouth * shape_k * jitter if mouth > 0.08 else 6
        xx = x0 + k * (bw + gapw)
        for dd in (g, d):
            dd.rounded_rectangle([S(xx), S(300 - hgt / 2), S(xx + bw), S(300 + hgt / 2)], radius=S(5), fill=CYAN + (255,))
    # bloom
    gs = glow.resize((RC // 2, RC // 2)).filter(ImageFilter.GaussianBlur(10)).resize(lay.size)
    out = Image.alpha_composite(gs, lay)
    out = out.resize((RC, RC), Image.LANCZOS)
    bob = int(8 * np.sin(t * 1.6))
    im.paste(out, (W // 2 - RC // 2 + int(turn * 6), DESK_Y + 40 - RC + bob), out)


# ---------------- illustrated human anchor v2 ----------------
AC, AS = 600, 2
SKIN_T, SKIN_B = (230, 178, 146), (200, 142, 110)
HAIR_T, HAIR_B = (58, 38, 32), (22, 14, 12)

def _gfill(size, top, bot):
    g = np.linspace(0, 1, size[1])[:, None, None]
    arr = (np.array(top) * (1 - g) + np.array(bot) * g).repeat(size[0], 1)
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")

def _paint(lay, mask_fn, top, bot):
    m = Image.new("L", lay.size, 0); mask_fn(ImageDraw.Draw(m)); lay.paste(_gfill(lay.size, top, bot), (0, 0), m)

def _S(*v): return [int(x * AS) for x in v]

def make_anchor_layers():
    size = (AC * AS, AC * AS)
    back = Image.new("RGBA", size, (0, 0, 0, 0))
    # soft backlight
    bl = Image.new("L", size, 0); ImageDraw.Draw(bl).ellipse(_S(130, 60, 470, 420), fill=120)
    back.paste(Image.new("RGBA", size, (90, 140, 255, 255)), (0, 0), bl.filter(ImageFilter.GaussianBlur(40 * AS)))
    # hair behind the head (long bob)
    if GENDER != "male":
        _paint(back, lambda d: d.rounded_rectangle(_S(178, 92, 422, 392), radius=120 * AS, fill=255), HAIR_T, HAIR_B)
    # body: blazer, shirt, lapels
    body = Image.new("RGBA", size, (0, 0, 0, 0))
    suit = ((58, 64, 82), (24, 28, 40)) if GENDER == "male" else ((40, 62, 132), (16, 26, 66))
    _paint(body, lambda d: d.rounded_rectangle(_S(88, 366, 512, 700), radius=130 * AS, fill=255), *suit)
    _paint(body, lambda d: d.polygon([tuple(_S(250, 372)), tuple(_S(350, 372)), tuple(_S(300, 470))], fill=255), (250, 250, 252), (214, 218, 230))
    lap = ((40, 46, 62), (16, 18, 28)) if GENDER == "male" else ((30, 48, 108), (12, 20, 54))
    for pts in ([(236, 372), (300, 480), (272, 560), (200, 400)], [(364, 372), (300, 480), (328, 560), (400, 400)]):
        _paint(body, lambda d, pts=pts: d.polygon([tuple(_S(*q)) for q in pts], fill=255), *lap)
    bd = ImageDraw.Draw(body)
    if GENDER == "male":   # tie
        _paint(body, lambda d: d.polygon([tuple(_S(*q)) for q in [(288, 384), (312, 384), (306, 400), (318, 520), (300, 545), (282, 520), (294, 400)]], fill=255), (190, 40, 50), (120, 20, 30))
        bd.line(_S(286, 380, 314, 380), fill=(240, 240, 245, 255), width=6 * AS)
    else:
        bd.arc(_S(268, 372, 332, 430), 20, 160, fill=(232, 190, 90, 255), width=3 * AS)        # necklace
        bd.ellipse(_S(294, 424, 306, 436), fill=(240, 200, 100, 255))
    bd.polygon([tuple(_S(410, 470)), tuple(_S(440, 470)), tuple(_S(432, 492)), tuple(_S(418, 492))], fill=SAFFRON + (255,))  # pocket square
    # neck with chin shadow
    neck = Image.new("RGBA", size, (0, 0, 0, 0))
    nw = 40 if GENDER == "male" else 34
    _paint(neck, lambda d: d.rounded_rectangle(_S(300 - nw, 290, 300 + nw, 392), radius=26 * AS, fill=255), (196, 138, 106), (214, 160, 128))
    sh = Image.new("L", size, 0); ImageDraw.Draw(sh).ellipse(_S(262, 300, 338, 352), fill=110)
    neck.paste(Image.new("RGBA", size, (150, 96, 70, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(8 * AS)))
    # head base: ears, face, hair front
    head = Image.new("RGBA", size, (0, 0, 0, 0))
    for ex in (206, 394):
        _paint(head, lambda d, ex=ex: d.ellipse(_S(ex - 16, 210, ex + 16, 262), fill=255), SKIN_T, SKIN_B)
    def face(d):
        if GENDER == "male":
            d.ellipse(_S(206, 116, 394, 318), fill=255); d.rounded_rectangle(_S(226, 200, 374, 346), radius=62 * AS, fill=255)
        else:
            d.ellipse(_S(210, 118, 390, 318), fill=255); d.ellipse(_S(232, 200, 368, 342), fill=255)
    _paint(head, face, SKIN_T, SKIN_B)
    shade = Image.new("L", size, 0); ImageDraw.Draw(shade).ellipse(_S(330, 140, 420, 330), fill=60)
    head.paste(Image.new("RGBA", size, (170, 110, 80, 255)), (0, 0), shade.filter(ImageFilter.GaussianBlur(18 * AS)))
    hd = ImageDraw.Draw(head)
    if GENDER == "male":   # light stubble on the jaw
        st_ = Image.new("L", size, 0); ImageDraw.Draw(st_).rounded_rectangle(_S(232, 262, 368, 344), radius=56 * AS, fill=46)
        head.paste(Image.new("RGBA", size, (90, 62, 50, 255)), (0, 0), st_.filter(ImageFilter.GaussianBlur(6 * AS)))
    else:
        for ex in (196, 404):  # earrings
            hd.ellipse(_S(ex - 6, 258, ex + 6, 270), fill=(242, 200, 100, 255))
    # hair front: side-swept fringe + crown
    def fringe(d):
        if GENDER == "male":   # short side-parted hair with a quiff
            d.chord(_S(200, 78, 400, 236), 180, 360, fill=255)
            d.polygon([tuple(_S(*q)) for q in [(200, 158), (226, 104), (300, 80), (372, 92), (402, 150), (396, 172), (350, 128), (262, 132), (214, 176)]], fill=255)
            d.rectangle(_S(200, 156, 214, 214), fill=255); d.rectangle(_S(386, 156, 400, 214), fill=255)   # sideburns
            return
        d.chord(_S(196, 84, 404, 240), 180, 360, fill=255)
        d.polygon([tuple(_S(*q)) for q in [(196, 162), (300, 112), (392, 150), (360, 132), (250, 186), (214, 232)]], fill=255)
        d.polygon([tuple(_S(*q)) for q in [(392, 150), (410, 190), (414, 300), (396, 280), (390, 200)]], fill=255)
        d.polygon([tuple(_S(*q)) for q in [(204, 168), (190, 300), (206, 286), (214, 214)]], fill=255)
    _paint(head, fringe, HAIR_T, HAIR_B)
    hl = Image.new("L", size, 0); ImageDraw.Draw(hl).arc(_S(232, 96, 372, 190), 205, 300, fill=150, width=6 * AS)
    head.paste(Image.new("RGBA", size, (140, 100, 88, 255)), (0, 0), hl.filter(ImageFilter.GaussianBlur(3 * AS)))
    return back, body, neck, head

A_BACK, A_BODY, A_NECK, A_HEAD = make_anchor_layers()

LIP_U = (176, 98, 92, 255) if GENDER == "male" else (196, 84, 96, 255)
LIP_L = (186, 108, 100, 255) if GENDER == "male" else (206, 94, 106, 255)

def draw_anchor(im, t, mouth, talk, blink, turn):
    head = A_HEAD.copy(); d = ImageDraw.Draw(head, "RGBA")
    S = _S
    look = turn * 3
    # blush (blended on its own layer)
    bl = Image.new("RGBA", head.size, (0, 0, 0, 0)); bd_ = ImageDraw.Draw(bl)
    for cx in (250, 350):
        bd_.ellipse(S(cx - 22, 262, cx + 22, 280), fill=(235, 110, 110, 30 if GENDER == "male" else 70))
    head.alpha_composite(bl.filter(ImageFilter.GaussianBlur(6 * AS)))
    d = ImageDraw.Draw(head, "RGBA")
    # eyes
    for ex in (258, 342):
        if blink:
            d.arc(S(ex - 20, 222, ex + 20, 242), 200, 340, fill=(40, 24, 20, 255), width=4 * AS)
        else:
            d.ellipse(S(ex - 20, 222, ex + 20, 246), fill=(252, 250, 248, 255))
            ix = ex + look
            d.ellipse(S(ix - 10, 223, ix + 10, 245), fill=(92, 56, 36, 255))
            d.ellipse(S(ix - 5, 229, ix + 5, 239), fill=(20, 12, 10, 255))
            d.ellipse(S(ix + 1, 226, ix + 6, 231), fill=(255, 255, 255, 255))
            d.arc(S(ex - 22, 218, ex + 22, 250), 195, 345, fill=(30, 18, 16, 255), width=4 * AS)   # upper lid + lashes
            side = 1 if ex > 300 else -1
            if GENDER != "male":
                d.line(S(ex + side * 20, 228, ex + side * 27, 222), fill=(30, 18, 16, 255), width=3 * AS)
    lift = 3 if mouth > 0.4 else 0
    for ex, sgn in ((258, -1), (342, 1)):
        d.arc(S(ex - 26, 196 - lift, ex + 26, 222 - lift), 200, 330, fill=(44, 28, 24, 255), width=(9 if GENDER == "male" else 6) * AS)
    # nose
    d.line(S(302, 238, 306, 268), fill=(186, 126, 96, 160), width=3 * AS)
    d.arc(S(288, 260, 314, 278), 20, 160, fill=(170, 110, 84, 200), width=3 * AS)
    # mouth
    my = 300; mo = 2 + 20 * min(1.0, mouth)
    if mouth > 0.1:
        d.ellipse(S(278, my - 6, 322, my + mo), fill=(110, 36, 44, 255))
        d.chord(S(282, my - 6, 318, my + 8), 180, 360, fill=(250, 250, 250, 255))       # teeth
        d.arc(S(276, my - 10, 324, my + 4), 200, 340, fill=LIP_U, width=4 * AS)  # upper lip
        d.arc(S(278, my - 6, 322, my + mo + 6), 20, 160, fill=LIP_L, width=5 * AS)  # lower lip
    else:
        d.arc(S(276, my - 14, 324, my + 8), 25, 155, fill=LIP_U, width=5 * AS)   # smile
    # assemble with head tilt
    ang = 2.2 * np.sin(t * 0.8) + turn * 1.5
    head_r = head.rotate(ang, resample=Image.BICUBIC, center=(300 * AS, 330 * AS))
    back_r = A_BACK.rotate(ang * 0.6, resample=Image.BICUBIC, center=(300 * AS, 330 * AS))
    out = Image.new("RGBA", head.size, (0, 0, 0, 0))
    for layer in (back_r, A_BODY, A_NECK, head_r):
        out = Image.alpha_composite(out, layer)
    out = out.resize((AC, AC), Image.LANCZOS)
    bob = int(3 * np.sin(t * 1.3))
    im.paste(out, (W // 2 - AC // 2, DESK_Y + 40 - AC + bob), out)

# ---------------- overlays ----------------
f_bug = font("InterDisplay-Black.otf", 34); f_small = font("Inter-Bold.otf", 28)
f_lt_tag = tfont("Inter-Bold.otf", 30 if not HI else 32); f_lt = tfont("InterDisplay-ExtraBold.otf", 46 if not HI else 48)
f_tick = tfont("Inter-SemiBold.otf", 32); f_stat = font("InterDisplay-Black.otf", 76); f_lab = tfont("Inter-SemiBold.otf", 30)
f_sub = tfont("Inter-SemiBold.otf", 36)
TICK = "   •   ".join(st["line"] for st in STORIES) + "   •   " + UI["follow"] + " " + HANDLE + "   •   "
TICK_W = f_tick.getlength(TICK)
PMASK = Image.fromarray(panel_mask(WALL[2], WALL[3], 26))

def chrome(im, d, gt, color):
    # channel bug
    d.rounded_rectangle([40, 120, 430, 186], radius=12, fill=(6, 10, 28, 210))
    for j, c in enumerate([SAFFRON, WHITE, (19, 136, 8)]):
        d.rectangle([58 + j * 14, 134, 68 + j * 14, 172], fill=c)
    d.text((112, 133), "THE DAILY BRIEF", font=f_bug, fill=WHITE)
    # LIVE + clock
    blink = 0.6 + 0.4 * np.sin(gt * 5)
    d.rounded_rectangle([760, 120, 880, 186], radius=12, fill=RED)
    d.ellipse([778, 143, 798, 163], fill=(255, 255, 255, int(255 * blink)))
    d.text((806, 136), "LIVE", font=f_small, fill=WHITE)
    d.rounded_rectangle([890, 120, 1040, 186], radius=12, fill=(6, 10, 28, 210))
    mins = 30 + int(gt // 60)
    d.text((910, 136), f"7:{mins:02d} PM", font=f_small, fill=WHITE)
    # ticker
    ty = 1625
    d.rectangle([0, ty, W, ty + 64], fill=(240, 242, 248))
    d.rectangle([0, ty, 190, ty + 64], fill=RED)
    d.text((26, ty + (8 if HI else 12)), UI["news"], font=f_lt_tag, fill=WHITE)
    off = (gt * 150) % TICK_W
    x = 210 - off
    while x < W:
        d.text((x, ty + 13), TICK, font=f_tick, fill=(14, 20, 46))
        x += TICK_W
    d.rectangle([0, ty, 190, ty + 64], fill=RED); d.text((26, ty + (8 if HI else 12)), UI["news"], font=f_lt_tag, fill=WHITE)

def tv_fx(im, kind, p):
    """TV switch on/off: p 0..1"""
    if kind == "on":
        if p >= 1: return im
        black = Image.new("RGB", (W, H), (0, 0, 0))
        if p < 0.35:
            q = p / 0.35; lw = int(W * ease(q)); d = ImageDraw.Draw(black)
            d.rectangle([(W - lw) // 2, H // 2 - 3, (W + lw) // 2, H // 2 + 3], fill=(230, 240, 255))
            return black
        q = ease((p - 0.35) / 0.65); hh = max(6, int(H * q))
        m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rectangle([0, (H - hh) // 2, W, (H + hh) // 2], fill=255)
        bright = Image.blend(im, Image.new("RGB", (W, H), (255, 255, 255)), 0.5 * (1 - q))
        black.paste(bright, (0, 0), m); return black
    else:  # off
        if p <= 0: return im
        black = Image.new("RGB", (W, H), (0, 0, 0))
        if p < 0.6:
            q = ease(p / 0.6); hh = max(6, int(H * (1 - q)))
            m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rectangle([0, (H - hh) // 2, W, (H + hh) // 2], fill=255)
            black.paste(Image.blend(im, Image.new("RGB", (W, H), (255, 255, 255)), 0.6 * q), (0, 0), m); return black
        q = (p - 0.6) / 0.4; lw = int(W * (1 - ease(q))); d = ImageDraw.Draw(black)
        if lw > 2:
            d.rectangle([(W - lw) // 2, H // 2 - 3, (W + lw) // 2, H // 2 + 3], fill=(230, 240, 255))
            d.ellipse([W // 2 - 8, H // 2 - 8, W // 2 + 8, H // 2 + 8], fill=(255, 255, 255))
        return black

SCAN = Image.new("RGBA", (W, H), (0, 0, 0, 0))
_sd = ImageDraw.Draw(SCAN)
for yy in range(0, H, 4): _sd.line([(0, yy), (W, yy)], fill=(0, 0, 0, 22))
_vig = Image.new("L", (W // 8, H // 8), 0); ImageDraw.Draw(_vig).rounded_rectangle([6, 6, W // 8 - 6, H // 8 - 6], radius=18, fill=255)
VIG = _vig.filter(ImageFilter.GaussianBlur(5)).resize((W, H))

def encode(name, fn, n):
    tmp = f"{name}.part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(fn(i).tobytes())
    p.stdin.close()
    if p.wait() != 0: sys.exit("ffmpeg failed " + name)
    os.replace(tmp, f"{name}.mp4")

def finish(im):
    im.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0), Image.eval(VIG, lambda v: 255 - v).point(lambda v: int(v * 0.55)))
    im.paste(SCAN, (0, 0), SCAN)
    return im

# ---------------- scenes ----------------
GT = [0.0]
def blink_at(gt): return (gt % 3.7) < 0.12

def render_scene(sc):
    n = int(round(sc["dur"] * FPS)); base = GT[0]
    idx = sc.get("idx"); st = STORIES[idx] if idx is not None else None
    color = (SAFFRON if st["region"] == "india" else TEAL) if st else SAFFRON
    ms = MapScene(st.get("map") or {"zoom": "world"}, color, (WALL[2], WALL[3]), label_font=(HFONT if HI else None)) if st else None
    if st:
        lt_lines, lt_h = layout(st["line"], f_lt, 900, 62 if HI else 56)
        dw, _ = layout(st.get("detail", ""), f_sub, 960, 46)
    def fr(i):
        t = i / FPS; gt = base + t
        im = STUDIO.copy(); d = ImageDraw.Draw(im, "RGBA")
        x, y, w, h = WALL
        # ---- video wall content ----
        if st:
            panel = Image.fromarray(ms.render(t))
            im.paste(panel, (x, y), PMASK)
            d.rounded_rectangle([x, y, x + w, y + h], radius=26, outline=color + (200,), width=4)
            tg = st["tag"]; tw = f_lt_tag.getlength(tg) + 40
            d.rounded_rectangle([x + 24, y + 24, x + 24 + tw, y + 80], radius=28, fill=color)
            d.text((x + 44, y + (31 if HI else 35)), tg, font=f_lt_tag, fill=NAVY)
            cnt = f"{idx + 1}/{N}"; d.rounded_rectangle([x + w - 110, y + 24, x + w - 24, y + 80], radius=28, fill=(6, 10, 28, 210))
            d.text((x + w - 92, y + 35), cnt, font=f_lt_tag, fill=WHITE)
            stt = st.get("stat")
            if stt:
                es = ease((t - sc["reveal"]) / 0.25)
                if es > 0:
                    val = stt["value"]; m = re.match(r"^([^\d]*)([\d.,]+)(.*)$", val)
                    if m:
                        num = float(m.group(2).replace(",", "")); dec = len(m.group(2).split(".")[1]) if "." in m.group(2) else 0
                        val = f"{m.group(1)}{num * min(1, (t - sc['reveal']) / 0.8):.{dec}f}{m.group(3)}"
                    bw = f_stat.getlength(val) + 70 + min(420, f_lab.getlength(stt["label"]) + 20)
                    bx, by = x + 24, y + h - 24 - 130 + int(30 * (1 - es))
                    d.rounded_rectangle([bx, by, bx + bw, by + 130], radius=22, fill=(6, 10, 28, int(225 * es)), outline=color + (int(255 * es),), width=3)
                    d.text((bx + 26, by + 18), val, font=f_stat, fill=color + (int(255 * es),))
                    lx = bx + 26 + f_stat.getlength(val) + 22
                    lw_, lh_ = layout(stt["label"], f_lab, 400, 34)
                    for ww, wx, wy in lw_:
                        d.text((lx + wx, by + (130 - lh_) // 2 + wy), ww, font=f_lab, fill=(230, 235, 245, int(255 * es)))
        else:  # intro / outro wall: big logo
            d.rounded_rectangle([x, y, x + w, y + h], radius=26, fill=(10, 18, 52), outline=(80, 140, 255, 160), width=4)
            fb = font("InterDisplay-Black.otf", 104)
            for j, c in enumerate([SAFFRON, WHITE, (19, 136, 8)]):
                d.rectangle([x + 230 + j * 190, y + 120, x + 400 + j * 190, y + 140], fill=c)
            pulse = 1 + 0.02 * np.sin(gt * 3)
            txt = "THE DAILY BRIEF"; fbs = font("InterDisplay-Black.otf", int(104 * pulse))
            d.text((x + (w - fbs.getlength(txt)) / 2, y + 180), txt, font=fbs, fill=WHITE)
            sub = cfg["date_long"] if sc["name"] == "intro" else UI["bye"]
            d.text((x + (w - f_lt.getlength(sub)) / 2, y + 330), sub, font=f_lt, fill=SAFFRON)
            if sc["name"] == "outro":
                fl = f"{UI['follow']} {HANDLE}"; fw = f_lt_tag.getlength(fl) + 60
                d.rounded_rectangle([x + (w - fw) / 2, y + 420, x + (w + fw) / 2, y + 486], radius=33, fill=WHITE)
                d.text((x + (w - fw) / 2 + 30, y + 434), fl, font=f_lt_tag, fill=NAVY)
        # ---- anchor + desk ----
        k = min(i, len(sc["env"]) - 1); mouth = float(sc["env"][k])
        talk = 1.0 if mouth > 0.15 else 0.3
        turn = np.sin(gt * 0.9) * 0.8 + (-1.2 if st and t < 0.6 else 0)
        draw_anchor(im, gt, mouth, talk, blink_at(gt), turn)
        im.paste(DESK, (0, DESK_Y), DESK)
        # ---- lower third ----
        if st:
            e = ease((t - 0.2) / 0.4)
            ly = 1400; lh = max(lt_h, 56) + 52
            lx = int(-W * (1 - e))
            d.rectangle([lx, ly, lx + W, ly + 46], fill=color)
            d.text((lx + 40, ly + (3 if HI else 7)), (UI["breaking"] if idx == 0 else "") + st["tag"], font=f_lt_tag, fill=NAVY)
            d.rectangle([lx, ly + 46, lx + W, ly + 46 + lh - 40], fill=(8, 12, 32, 235))
            for ww, wx, wy in lt_lines:
                d.text((lx + 40 + wx, ly + 56 + wy), ww, font=f_lt, fill=WHITE)
            # live subtitle of the explanation (inside the wall's lower area)
            if dw and t > sc["det_start"] and not (st.get("stat") and t > sc["reveal"] - 0.05):
                pass
        chrome(im, d, gt, color)
        # wipe between stories
        if st and i < 9:
            wx_ = int(W * 1.2 * ease(i / 9)) - 200
            d.rectangle([wx_, 0, wx_ + 200, H], fill=color + (int(220 * (1 - i / 9)),))
        im = finish(im)
        if sc["name"] == "intro": im = tv_fx(im, "on", t / 1.1)
        if sc["name"] == "outro": im = tv_fx(im, "off", (t - (sc["dur"] - 1.2)) / 1.1)
        return im
    if STILLS:
        for fr_t in (0.5, sc["dur"] * 0.75):
            fr(int(fr_t * FPS)).save(f"still_{sc['name']}_{int(fr_t * 10)}.png")
    else:
        encode(sc["name"], fr, n)
    GT[0] += sc["dur"]

for sc in scenes:
    render_scene(sc)
if STILLS:
    sys.exit()

names = [sc["name"] for sc in scenes]
open("v.txt", "w").write("".join(f"file '{n}.mp4'\n" for n in names))
open("a.txt", "w").write("".join(f"file '{n}.wav'\n" for n in names))
subprocess.run("ffmpeg -y -loglevel error -f concat -safe 0 -i v.txt -c copy video.mp4", shell=True, check=True)
subprocess.run("ffmpeg -y -loglevel error -f concat -safe 0 -i a.txt -c copy voice.wav", shell=True, check=True)
subprocess.run(["python3", os.path.join(HERE, "music.py"), str(TOTAL + 0.5), "music.wav"], check=True)
subprocess.run(
    'ffmpeg -y -loglevel error -i voice.wav -i music.wav -filter_complex '
    '"[0:a]aresample=44100,volume=1.6,asplit=2[v][sc];[1:a]volume=0.26[m];'
    '[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];'
    '[v][md]amix=inputs=2:duration=first:normalize=0,afade=t=out:st=%.2f:d=1.0,alimiter=limit=0.95[a]" '
    '-map "[a]" -c:a pcm_s16le mixed.wav' % (TOTAL - 1.0), shell=True, check=True)
subprocess.run('ffmpeg -y -loglevel error -i video.mp4 -i mixed.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k '
               '-shortest -movflags +faststart final.mp4', shell=True, check=True)
os.makedirs(os.path.dirname(OUT), exist_ok=True); os.replace("final.mp4", OUT)
print("done", OUT, round(TOTAL, 2))
