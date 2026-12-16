"""Daily Brief v2 — algorithm-tuned reel: instant hook, ~30s, karaoke captions, share CTA."""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
F = "/usr/share/fonts/opentype/inter/"
def font(n, s): return ImageFont.truetype(F + n, s)
WHITE, GREY, DIM = (245, 247, 252), (170, 180, 205), (95, 105, 140)
SAFFRON, TEAL, GREEN, RED = (255, 153, 51), (38, 214, 196), (19, 136, 8), (255, 72, 88)
_cfg = json.load(open(os.path.abspath(sys.argv[2])))
HANDLE = _cfg.get("handle", "@thedailybrief.ayush")
DATE = _cfg["date_label"]            # e.g. "16 DEC 2026"
DATE_LONG = _cfg["date_long"]        # e.g. DATE_LONG
DATE_SPOKEN = _cfg["date_spoken"]    # e.g. "December sixteenth"
OUTPUT = os.path.abspath(_cfg["output"])
# each story: tag, region ("india"|"world"), line (on screen), spoken (TTS-friendly), detail (optional)
STORIES = [(st["tag"], SAFFRON if st["region"] == "india" else TEAL, st["line"], st.get("detail", ""))
           for st in _cfg["stories"]]
SPOKEN = [st["spoken"] for st in _cfg["stories"]]
STATS = [st.get("stat") for st in _cfg["stories"]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from icons import draw_icon, pick_icon
ICONS = [pick_icon(st["tag"], st.get("icon")) for st in _cfg["stories"]]
DET_SPOKEN = [st.get("detail_spoken") or st.get("detail", "") for st in _cfg["stories"]]
_NUM = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
HOOK_SPOKEN = f"Plus {_NUM.get(len(STORIES) - 1, len(STORIES) - 1)} more stories you need today."
OUTRO_SPOKEN = "Send this to someone who missed the news. Follow for tomorrow's brief."
N = len(STORIES)
LEAD, TAIL = 0.12, 0.45
INTRO = 1.0   # seconds of big animated topic intro at the start of each story
def _lead(name): return 0.35 if name in ("si", "se") else (LEAD + INTRO if name[1:].isdigit() and name != "s99" else LEAD)

out = sys.argv[1]; os.makedirs(out, exist_ok=True); os.chdir(out)
KDIR = os.environ.get("KOKORO_DIR", "/home/claude/tts")

# ---------------- voice ----------------
from kokoro_onnx import Kokoro
K = Kokoro(f"{KDIR}/kokoro.onnx", f"{KDIR}/voices.bin")
def tts(text):
    a, sr = K.create(text, voice="af_heart", speed=1.27, lang="en-us")
    a = np.asarray(a, np.float32); nz = np.where(np.abs(a) > 0.01)[0]
    return a[max(nz[0] - 150, 0): nz[-1] + 600], sr

scenes = []  # (name, audio, speech_seconds_list) ; scene 0 = story1 + hook line
for i, s in enumerate(SPOKEN):
    a, sr = tts(s)
    head = len(a) / sr; parts = [a]; det_start = det_len = 0.0
    if DET_SPOKEN[i]:
        b, _ = tts(DET_SPOKEN[i]); gap = np.zeros(int(0.3 * sr), np.float32)
        det_start = head + 0.3; det_len = len(b) / sr; parts += [gap, b]
    end = sum(len(x) for x in parts) / sr
    if i == 0:
        h, _ = tts(HOOK_SPOKEN); parts += [np.zeros(int(0.2 * sr), np.float32), h]
    reveal = (det_start + det_len * 0.35) if det_len else head * 0.8
    scenes.append((f"s{i:02d}", np.concatenate(parts), sr, (head, det_start, det_len, end, reveal)))
a, sr = tts(OUTRO_SPOKEN); scenes.append(("s99", a, sr, len(a) / sr))
a, sr = tts(f"This is The Daily Brief, for {DATE_SPOKEN}."); scenes.insert(0, ("si", a, sr, len(a) / sr))
a, sr = tts("See you tomorrow."); scenes.append(("se", a, sr, len(a) / sr))

def whoosh(sr, dur=0.7, up=True):
    n = int(dur * sr); t = np.arange(n) / sr; rng = np.random.default_rng(3)
    x = rng.standard_normal(n); y = np.zeros(n); a_ = 0.0
    for k in range(n):  # sweeping one-pole lowpass
        fc = (0.02 + 0.25 * (k / n if up else 1 - k / n)); a_ += fc * (x[k] - a_); y[k] = a_
    env = np.sin(np.pi * t / dur) ** 2
    return (y / np.abs(y).max() * env * 0.35).astype(np.float32)

durs = {}
for name, a, sr, sp in scenes:
    d = round((_lead(name) + len(a) / sr + TAIL) * FPS) / FPS
    if name == "s99": d += 0.4
    if name == "si": d = max(d, 2.2)
    if name == "se": d = max(d, 2.4)
    durs[name] = (d, sp)
    lead = _lead(name)
    buf = np.zeros(int(round(d * sr)), np.float32); s0 = int(lead * sr); buf[s0:s0 + len(a)] = a
    if name in ("si", "se"):
        w = whoosh(sr, 0.7); buf[:len(w)] += w
    elif name.startswith("s0") or name.startswith("s1"):
        w = whoosh(sr, 0.45); buf[:len(w)] += w * 0.8
        if STATS[int(name[1:])]:
            r0 = int((LEAD + INTRO + sp[4]) * sr); tt = np.arange(int(0.18 * sr)) / sr
            pop = (np.sin(2 * np.pi * (880 + 900 * tt) * tt) * np.exp(-tt * 28) * 0.22).astype(np.float32)
            buf[r0:r0 + len(pop)] += pop[:max(0, len(buf) - r0)]
    sf.write(f"{name}.wav", buf, sr)
print({k: round(v[0], 2) for k, v in durs.items()}, "total", round(sum(v[0] for v in durs.values()), 2))

# ---------------- visuals ----------------
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3

def make_bg():
    bw, bh = W + 120, H + 120
    g = np.linspace(0, 1, bh)[:, None]
    top, bot = np.array([8, 11, 28]), np.array([20, 26, 60])
    bg = (top * (1 - g) + bot * g)[:, None, :].repeat(bw, 1)
    glow = Image.new("RGB", (bw // 4, bh // 4)); gd = ImageDraw.Draw(glow)
    gd.ellipse([170, -70, 350, 110], fill=(70, 40, 100)); gd.ellipse([-90, 330, 120, 540], fill=(15, 70, 95))
    glow = np.asarray(glow.filter(ImageFilter.GaussianBlur(40)).resize((bw, bh)), dtype=float)
    return Image.fromarray(np.clip(bg + glow, 0, 255).astype(np.uint8)).convert("RGBA")
BIGBG = make_bg()
def bg_at(t):  # slow drift keeps motion on screen
    x = int(60 + 50 * np.sin(t * 0.35)); y = int(60 + 50 * np.cos(t * 0.27))
    return BIGBG.crop((x, y, x + W, y + H))

f_top = font("InterDisplay-Black.otf", 32); f_date = font("Inter-SemiBold.otf", 28)
f_tag = font("Inter-Bold.otf", 30); f_cap = font("InterDisplay-ExtraBold.otf", 78)
f_det = font("Inter-Medium.otf", 38); f_cnt = font("Inter-Bold.otf", 30)
f_body = font("Inter-Medium.otf", 44)
f_lab = font("Inter-SemiBold.otf", 34)
def _ghost(word):
    fg = font("InterDisplay-Black.otf", 380); w_ = int(fg.getlength(word + "   ")) * 3
    im = Image.new("RGBA", (w_, 420), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    x = 0
    while x < w_:
        g.text((x, 0), word, font=fg, fill=(255, 255, 255, 14)); x += int(fg.getlength(word + "  "))
    return im
GHOST = {"INDIA": _ghost("INDIA"), "WORLD": _ghost("WORLD")}
f_handle = font("Inter-SemiBold.otf", 30)

def chrome(im, idx, color, t_frac, a=1.0):
    d = ImageDraw.Draw(im, "RGBA")
    al = int(255 * a)
    for j, c in enumerate([SAFFRON, WHITE, GREEN]):
        d.rectangle([60 + 16 * j, 232, 72 + 16 * j, 272], fill=c + (al,))
    d.text((122, 232), "THE DAILY BRIEF", font=f_top, fill=WHITE + (al,))
    s = DATE; d.text((W - 60 - f_date.getlength(s), 236), s, font=f_date, fill=GREY + (al,))
    if idx is not None:  # segmented progress (stories-style)
        seg = (W - 120 - (N - 1) * 10) / N
        for i in range(N):
            x0 = 60 + i * (seg + 10)
            d.rounded_rectangle([x0, 300, x0 + seg, 308], radius=4, fill=(55, 65, 105, al))
            fill = 1.0 if i < idx else (t_frac if i == idx else 0)
            if fill > 0:
                d.rounded_rectangle([x0, 300, x0 + seg * fill, 308], radius=4,
                                    fill=(SAFFRON if STORIES[i][1] == SAFFRON else TEAL) + (al,))
    if idx is not None and idx >= N: d.text((60, 1500), HANDLE, font=f_handle, fill=GREY + (int(al * 0.9),))

def layout_words(text, fnt, width, lh):
    words, pos, x, y = text.split(), [], 0, 0
    for w in words:
        wl = fnt.getlength(w); sp = fnt.getlength(" ")
        if x > 0 and x + wl > width: x, y = 0, y + lh
        pos.append((w, x, y)); x += wl + sp
    return pos, y + lh

def word_times(words, speech):
    wts = np.array([len(re.sub(r"[^\w]", "", w)) + 2 + (4 if w[-1] in ",.;" else 0) for w in words], float)
    c = np.concatenate([[0], np.cumsum(wts)]) / wts.sum() * speech
    return c[:-1]

def encode(name, fn, n):
    tmp = f"{name}.part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(fn(i).convert("RGB").tobytes())
    p.stdin.close()
    if p.wait() != 0: sys.exit("ffmpeg failed " + name)
    os.replace(tmp, f"{name}.mp4")

T0 = 0.0  # global time for bg drift
MAP_X, MAP_Y, PW, PH = 60, 330, 960, 470
CW = 880                                   # text column width (keeps clear of Instagram's right-side buttons)
f_cap2 = font("InterDisplay-ExtraBold.otf", 72)
f_det2 = font("Inter-Medium.otf", 40)
_rng = np.random.default_rng(7)
PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(25, 70), _rng.uniform(2, 5), _rng.uniform(0, 6.28)) for _ in range(46)]
from mapviz import MapScene, panel_mask
PMASK = Image.fromarray(panel_mask(PW, PH))
MAPS = [st.get("map") for st in _cfg["stories"]]

def default_map(region):
    if region == "india":
        return {"highlight": ["India"], "zoom": "country", "focus": [80, 22]}
    return {"zoom": "world", "focus": [30, 25]}

def story(idx, name, stills=False):
    global T0
    tag, color, line, detail = STORIES[idx]
    d, (speech, det_start, det_len, speech_end, reveal) = durs[name]; n = round(d * FPS)
    stat = STATS[idx]
    ghost = GHOST["INDIA" if color == SAFFRON else "WORLD"]
    ms = MapScene(MAPS[idx] or default_map("india" if color == SAFFRON else "world"), color, (PW, PH))
    words, hgt = layout_words(line, f_cap2, CW + 20, 84)
    wt = word_times([w for w, _, _ in words], speech)
    dwords, dh = layout_words(detail, f_det2, CW, 54) if detail else ([], 0)
    dwt = det_start + word_times([w for w, _, _ in dwords], det_len) if dwords else []
    pill_w = int(f_tag.getlength(tag)) + 56
    top = MAP_Y + PH + 30
    cap_y = top + 90
    det_y = cap_y + hgt + 24
    base_t = T0
    def fr(i):
        t = i / FPS; im = bg_at(base_t + t)
        gx = int(t * 45) % (ghost.width - W); im.alpha_composite(ghost.crop((gx, 0, gx + W, ghost.height)), (0, 1560))
        im = im.convert("RGB"); d_ = ImageDraw.Draw(im, "RGBA")
        # floating light particles
        for (px, py, sp, sz, ph) in PARTS:
            y = (py - (base_t + t) * sp) % H; a = int(70 + 60 * np.sin(t * 2 + ph))
            d_.ellipse([px - sz, y - sz, px + sz, y + sz], fill=color + (a,))
        chrome(im, idx, color, min(1, i / (n - 1)))
        NI = int(INTRO * FPS); ic_ = i - NI          # text starts after the map's opening zoom
        sx = int(W * 0.45 * (1 - ease(ic_ / 10))) if ic_ >= 0 else W * 3
        # --- animated map panel ---
        pe = ease(i / 8)
        panel = Image.fromarray(ms.render(t))
        if pe < 1:
            sc = 0.9 + 0.1 * pe
            pw2, ph2 = int(PW * sc), int(PH * sc)
            panel = panel.resize((pw2, ph2)); mk = PMASK.resize((pw2, ph2)).point(lambda v: int(v * pe))
            im.paste(panel, (MAP_X + (PW - pw2) // 2, MAP_Y + (PH - ph2) // 2), mk)
        else:
            im.paste(panel, (MAP_X, MAP_Y), PMASK)
        d_.rounded_rectangle([MAP_X, MAP_Y, MAP_X + PW, MAP_Y + PH], radius=36, outline=color + (int(110 * pe),), width=3)
        hw = f_handle.getlength(HANDLE) + 32
        d_.rounded_rectangle([MAP_X + 20, MAP_Y + PH - 62, MAP_X + 20 + hw, MAP_Y + PH - 20], radius=21, fill=(6, 10, 26, 190))
        d_.text((MAP_X + 36, MAP_Y + PH - 56), HANDLE, font=f_handle, fill=(220, 226, 240))
        if idx == 0:  # hook: TOP STORY badge on the map
            e = ease(i / 6); blink = 0.75 + 0.25 * np.sin(t * 8)
            d_.rounded_rectangle([MAP_X + 20, MAP_Y + 20, MAP_X + 20 + int(250 * e), MAP_Y + 76], radius=10, fill=RED + (int(255 * e),))
            if e > 0.6:
                d_.ellipse([MAP_X + 38, MAP_Y + 36, MAP_X + 60, MAP_Y + 58], fill=(255, 255, 255, int(255 * blink)))
                d_.text((MAP_X + 72, MAP_Y + 31), "TOP STORY", font=f_tag, fill=WHITE)
        e = ease(ic_ / 8)
        x0 = int(60 - 80 * (1 - e)) + sx
        d_.rounded_rectangle([x0, top, x0 + pill_w, top + 62], radius=31, fill=color + (int(255 * e),))
        d_.text((x0 + 28, top + 13), tag, font=f_tag, fill=(12, 16, 36, int(255 * e)))
        cnt = f"{idx + 1}/{N}"; d_.text((60 + CW - f_cnt.getlength(cnt), top + 14), cnt, font=f_cnt, fill=GREY)
        ts = t - LEAD - INTRO
        for k, (w, wx, wy) in enumerate(words):
            ap = ease((ts - wt[k] + 0.12) / 0.12) if ts > wt[k] - 0.12 else 0
            if 0 <= ic_ < 3: ap = max(ap, 0.35 * ease(ic_ / 3))
            spoken = ts >= wt[k]
            cur = spoken and (ts < wt[k + 1] if k + 1 < len(words) else ts < speech)
            col = (12, 16, 36) if cur else (WHITE if spoken else DIM)
            dy = int(12 * (1 - ap)) if spoken else 0
            if cur:
                bw = f_cap2.getlength(w)
                d_.rounded_rectangle([60 + wx - 8 + sx, cap_y + wy - 2, 60 + wx + bw + 8 + sx, cap_y + wy + 82], radius=12, fill=color)
            d_.text((60 + wx + sx, cap_y + wy + dy), w, font=f_cap2, fill=col)
        if dwords:
            eb = ease((ts - speech + 0.1) / 0.3)
            if eb > 0:
                d_.rectangle([62, det_y, 62 + int(90 * eb), det_y + 6], fill=color)
                for k, (w, wx, wy) in enumerate(dwords):
                    spoken = ts >= dwt[k]
                    cur = spoken and (ts < dwt[k + 1] if k + 1 < len(dwords) else ts < det_start + det_len)
                    col = color if cur else ((225, 230, 242) if spoken else (120, 130, 165))
                    d_.text((62 + wx + sx, det_y + 22 + wy + int(14 * (1 - eb))), w, font=f_det2, fill=col + (int(255 * eb),))
        if stat:
            es = ease((ts - reveal) / 0.22)
            if es > 0:
                sy = det_y + 22 + dh + 34
                val = stat["value"]; m = re.match(r"^([^\d]*)([\d.,]+)(.*)$", val)
                if m:
                    num = float(m.group(2).replace(",", "")); dec = len(m.group(2).split(".")[1]) if "." in m.group(2) else 0
                    val = f"{m.group(1)}{num * min(1, (ts - reveal) / 0.8):.{dec}f}{m.group(3)}"
                scl = 0.85 + 0.15 * es + 0.06 * np.sin(min(1, es) * np.pi)
                bh_ = 150
                d_.rounded_rectangle([60 + sx, sy, 60 + sx + CW, sy + bh_], radius=26, fill=color + (int(40 * es),),
                                     outline=color + (int(255 * es),), width=4)
                fstat = font("InterDisplay-Black.otf", int(84 * scl))
                d_.text((92 + sx, sy + 20), val, font=fstat, fill=color + (int(255 * es),))
                vx = 92 + sx + fstat.getlength(val) + 28
                lab = layout_words(stat["label"], f_lab, 60 + CW - vx - 30, 42)[0]
                ly = sy + (bh_ - 42 * (max(w[2] for w in lab) // 42 + 1)) // 2 if lab else sy
                for w, wx, wy in lab:
                    d_.text((vx + wx, ly + wy), w, font=f_lab, fill=(225, 230, 242, int(255 * es)))
        if idx == 0:
            eh = ease((ts - speech_end - 0.1) / 0.25)
            if eh > 0:
                msg = f"+{N - 1} more stories  ↓"
                fm = font("Inter-Bold.otf", 36)
                mw = fm.getlength(msg) + 36
                d_.rounded_rectangle([MAP_X + PW - 20 - mw, MAP_Y + 20, MAP_X + PW - 20, MAP_Y + 74], radius=27, fill=(6, 10, 26, int(200 * eh)))
                d_.text((MAP_X + PW - 2 - mw, MAP_Y + 27), msg, font=fm, fill=SAFFRON + (int(255 * eh),))
        if i < 10:  # coloured wipe transition
            wx_ = int(W * 1.2 * ease(i / 10)) - 160
            d_.rectangle([wx_, 0, wx_ + 160, H], fill=color + (int(200 * (1 - i / 10)),))
        return im
    if stills:
        fr(int(n * 0.7)).convert("RGB").save(f"still_{name}.png")
        fr(int(INTRO * FPS * 0.6)).convert("RGB").save(f"intro_{name}.png")
    else:
        encode(name, fr, n)
    T0 += d

def outro(stills=False):
    global T0
    d, speech = durs["s99"]; n = round(d * FPS); base = T0
    f1 = font("InterDisplay-Black.otf", 92); f2 = font("Inter-Bold.otf", 44)
    def fr(i):
        t = i / FPS; im = bg_at(base + t); dr = ImageDraw.Draw(im, "RGBA")
        chrome(im, N, TEAL, 1)
        e1, e2, e3 = ease(i / 8), ease((i - 10) / 8), ease((i - 18) / 8)
        # paper-plane style send icon
        cx, cy = 140, 700
        dr.polygon([(cx - 60, cy), (cx + 70, cy - 55), (cx + 20, cy + 70), (cx + 5, cy + 15)], fill=SAFFRON + (int(255 * e1),))
        dr.text((60, 820 + int(40 * (1 - e1))), "Send this to", font=f1, fill=WHITE + (int(255 * e1),))
        dr.text((60, 925 + int(40 * (1 - e1))), "someone who", font=f1, fill=WHITE + (int(255 * e1),))
        dr.text((60, 1030 + int(40 * (1 - e1))), "missed the news.", font=f1, fill=SAFFRON + (int(255 * e1),))
        bwid = int(f2.getlength(f"Follow {HANDLE}")) + 80
        dr.rounded_rectangle([60, 1200, 60 + int(bwid * e2), 1290], radius=45, fill=WHITE + (int(255 * e2),))
        if e2 > 0.7:
            dr.text((100, 1222), f"Follow {HANDLE}", font=f2, fill=(12, 16, 36))
        dr.text((60, 1330), "New brief every day · India + World", font=f_det, fill=GREY + (int(255 * e3),))
        return im
    if stills: fr(n - 5).convert("RGB").save("still_s99.png")
    else: encode("s99", fr, n)

def brand_scene(name, stills=False):
    global T0
    d, speech = durs[name]; n = round(d * FPS); base = T0
    fb = font("InterDisplay-Black.otf", 150); fd = font("Inter-Bold.otf", 40); fs = font("Inter-SemiBold.otf", 38)
    is_end = name == "se"
    def fr(i):
        t = i / FPS; im = bg_at(base + t); dr = ImageDraw.Draw(im, "RGBA")
        o = 1.0 if not is_end else min(1.0, (n - 1 - i) / 8)
        # tricolour bars sweep in
        for j, c in enumerate([SAFFRON, WHITE, GREEN]):
            e = ease((i - j * 2) / 9)
            dr.rectangle([0, 620 + j * 26, int(W * e * (0.55 if not is_end else 0.4)), 638 + j * 26], fill=c + (int(255 * o),))
        lines = ["THE", "DAILY", "BRIEF"]
        for k, l in enumerate(lines):
            e = ease((i - 5 - k * 3) / 10)
            dr.text((60 + int(140 * (1 - e)), 730 + k * 150), l, font=fb, fill=WHITE + (int(255 * e * o),))
        e2 = ease((i - 16) / 10)
        if is_end:
            dr.text((60, 1210 + int(30 * (1 - e2))), "See you tomorrow.", font=font("InterDisplay-Black.otf", 72), fill=SAFFRON + (int(255 * e2 * o),))
            dr.text((60, 1310), HANDLE + "  ·  Follow for daily news", font=fs, fill=GREY + (int(255 * e2 * o),))
        else:
            pw = int(fd.getlength(DATE_LONG)) + 50
            dr.rounded_rectangle([60, 1210, 60 + int(pw * e2), 1278], radius=34, fill=SAFFRON + (int(255 * e2),))
            if e2 > 0.8: dr.text((85, 1222), DATE_LONG, font=fd, fill=(12, 16, 36))
            e3 = ease((i - 24) / 10)
            dr.text((60, 1310 + int(20 * (1 - e3))), "India + World  ·  Top 6 stories today", font=fs, fill=GREY + (int(255 * e3),))
            # quick flash-out into the hook
            if i > n - 5:
                dr.rectangle([0, 0, W, H], fill=(255, 255, 255, int(140 * (i - (n - 5)) / 5)))
        if not is_end: dr.text((60, 1500), HANDLE, font=f_handle, fill=GREY + (int(230 * o),))
        return im
    if stills: fr(int(n * 0.85)).convert("RGB").save(f"still_{name}.png")
    else: encode(name, fr, n)
    T0 += d

stills = len(sys.argv) > 3 and sys.argv[3] == "stills"
brand_scene("si", stills)
for k in range(N): story(k, f"s{k:02d}", stills)
outro(stills)
brand_scene("se", stills)
if stills: sys.exit()

# ---------------- music + mix ----------------
total = sum(v[0] for v in durs.values())
names = ["si"] + [f"s{k:02d}" for k in range(N)] + ["s99", "se"]
open("v.txt", "w").write("".join(f"file '{n}.mp4'\n" for n in names))
open("a.txt", "w").write("".join(f"file '{n}.wav'\n" for n in names))
subprocess.run("ffmpeg -y -loglevel error -f concat -safe 0 -i v.txt -c copy video.mp4", shell=True, check=True)
subprocess.run("ffmpeg -y -loglevel error -f concat -safe 0 -i a.txt -c copy voice.wav", shell=True, check=True)
subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.py"), str(total + 0.5), "music.wav"], check=True)
subprocess.run(
    'ffmpeg -y -loglevel error -i voice.wav -i music.wav -filter_complex '
    '"[0:a]aresample=44100,volume=1.6,asplit=2[v][sc];[1:a]volume=0.32[m];'
    '[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];'
    '[v][md]amix=inputs=2:duration=first:normalize=0,afade=t=out:st=%.2f:d=0.8,alimiter=limit=0.95[a]" '
    '-map "[a]" -c:a pcm_s16le mixed.wav' % (total - 0.8), shell=True, check=True)
subprocess.run('ffmpeg -y -loglevel error -i video.mp4 -i mixed.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k '
               '-shortest -movflags +faststart final.mp4', shell=True, check=True)
os.makedirs(os.path.dirname(OUTPUT), exist_ok=True); os.replace("final.mp4", OUTPUT)
print("done", OUTPUT, round(total, 2))
