"""Eye-catching Reel covers (1080x1920) for The Daily Brief.

usage: python3 scripts/cover.py <config.json>
config: {"video": path, "t": seconds for the background frame, "out": path, "style": "shock"|"bar"|"face",
         "kicker": small top line, "l1": first big line (Hindi ok), "num": big number/word in Latin (yellow),
         "l2": text after num, "emoji": "🛢️", "flag": "in", "arrow": "up"|"down"|null, "date": "21 DEC"}
Big text sits in the middle 1080x1080 so it still reads in the square profile-grid crop.
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
INTER = "/usr/share/fonts/opentype/inter/"
W, H = 1080, 1920
EMO = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)

def font(kind, size):
    p = {"hib": os.path.join(HERE, "fonts", "Hind-700.ttf"), "black": INTER + "InterDisplay-Black.otf",
         "bold": INTER + "Inter-SemiBold.otf"}[kind]
    return ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)

def isdeva(s): return any("\u0900" <= c <= "\u097f" for c in s)
def fnt(s, size): return font("hib" if isdeva(s) else "black", size)

def emoji(ch, size):
    im = Image.new("RGBA", (160, 160)); ImageDraw.Draw(im).text((10, 10), ch, font=EMO, embedded_color=True)
    im = im.crop(im.getbbox()); k = size / max(im.size)
    return im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)

def shadow_paste(base, im, xy, blur=24, off=(0, 18), alpha=170):
    sh = Image.new("RGBA", base.size); m = Image.new("RGBA", im.size, (0, 0, 0, alpha))
    sh.paste(m, (xy[0] + off[0], xy[1] + off[1]), im)
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur))); base.alpha_composite(im, xy)

def flag_face(code, R, look=(-0.6, 0.2), worried=True):
    fl = Image.open(os.path.join(HERE, "data", "flags", code + ".png")).convert("RGBA")
    s = min(fl.size); fl = fl.crop(((fl.width - s) // 2, (fl.height - s) // 2, (fl.width + s) // 2, (fl.height + s) // 2)).resize((2 * R, 2 * R))
    mk = Image.new("L", (2 * R, 2 * R)); ImageDraw.Draw(mk).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
    out = Image.new("RGBA", (2 * R + 40, 2 * R + 40)); out.paste(fl, (20, 20), mk)
    d = ImageDraw.Draw(out); c = R + 20
    d.ellipse([20, 20, 20 + 2 * R, 20 + 2 * R], outline="white", width=max(6, R // 14))
    er, ex, ey = R * 0.22, R * 0.36, c - R * 0.1
    for sx in (-1, 1):
        x = c + sx * ex
        d.ellipse([x - er, ey - er * 1.25, x + er, ey + er * 1.25], fill="white", outline=(20, 20, 20), width=max(4, R // 25))
        pr = er * 0.55; px, py = x + look[0] * er * 0.4, ey + look[1] * er * 0.4
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(15, 15, 15))
        d.ellipse([px - pr * 0.1, py - pr * 0.75, px + pr * 0.45, py - pr * 0.2], fill="white")
        if worried:  # slanted eyebrows
            d.line([x - er * 1.1, ey - er * 1.75 - sx * er * 0.35, x + er * 1.1, ey - er * 1.75 + sx * er * 0.35], fill=(20, 20, 20), width=max(6, R // 16))
    if worried:  # small open "o" mouth
        d.ellipse([c - R * 0.12, c + R * 0.38, c + R * 0.12, c + R * 0.62], fill=(25, 15, 15), outline="white", width=3)
    else:  # big happy grin
        d.chord([c - R * 0.34, c + R * 0.18, c + R * 0.34, c + R * 0.72], 0, 180, fill=(40, 15, 15), outline="white", width=max(4, R // 25))
    return out

def text_line(d, parts, y, stroke=14, cx=W / 2):
    tot = sum(fn.getlength(t) for t, fn, _ in parts); x = cx - tot / 2
    for t, fn, col in parts:
        d.text((x + 8, y + 12), t, font=fn, fill=(0, 0, 0, 150), stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
        d.text((x, y), t, font=fn, fill=col, stroke_width=stroke, stroke_fill=(12, 12, 12)); x += fn.getlength(t)

def fit(parts, maxw):
    """shrink a line until it fits maxw"""
    while sum(fn.getlength(t) for t, fn, _ in parts) > maxw:
        parts = [(t, ImageFont.truetype(fn.path, int(fn.size * 0.94), layout_engine=ImageFont.Layout.RAQM), c) for t, fn, c in parts]
    return parts

def background(cfg):
    tmp = "/tmp/_cover_bg.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(cfg.get("t", 3)), "-i", cfg["video"], "-frames:v", "1", tmp], check=True)
    return Image.open(tmp).convert("RGB").resize((W, H))

def arrow(d, x, y, h, up=True, col=(255, 45, 45)):
    w = h * 0.55
    if up: pts = [(x, y - h / 2), (x + w / 2, y), (x + w / 5, y), (x + w / 5, y + h / 2), (x - w / 5, y + h / 2), (x - w / 5, y), (x - w / 2, y)]
    else: pts = [(x, y + h / 2), (x + w / 2, y), (x + w / 5, y), (x + w / 5, y - h / 2), (x - w / 5, y - h / 2), (x - w / 5, y), (x - w / 2, y)]
    d.polygon(pts, fill=col, outline="white", width=8)

def make(cfg):
    st = cfg.get("style", "shock"); bg = background(cfg)
    Y_YEL, WHITE, RED = (255, 214, 0), (255, 255, 255), (235, 35, 45)
    if st == "shock":
        # zoomed, punchy map with a red vignette
        b = bg.crop((60, 520, 1020, 1226)).resize((W, int(706 * W / 960))).filter(ImageFilter.GaussianBlur(3))
        c = Image.new("RGBA", (W, H), (18, 4, 8, 255)); c.paste(b.point(lambda v: int(v * 0.55)), (0, (H - b.height) // 2 - 80))
        vg = Image.new("L", (W, H)); dv = ImageDraw.Draw(vg)
        for i in range(60): dv.ellipse([-300 + i * 8, -200 + i * 10, W + 300 - i * 8, H + 200 - i * 10], fill=int(i * 3.4))
        c = Image.composite(c, Image.new("RGBA", (W, H), (120, 0, 10, 255)), vg.filter(ImageFilter.GaussianBlur(40)))
    elif st == "bar":
        c = bg.filter(ImageFilter.GaussianBlur(1)).point(lambda v: int(v * 0.8)).convert("RGBA")
        g = Image.new("L", (1, H))
        for y in range(H): g.putpixel((0, y), 255 if y < 470 else max(0, int(255 - (y - 470) * 3)))
        c = Image.composite(Image.new("RGBA", (W, H), (6, 10, 24, 255)), c, g.resize((W, H)))
    else:  # face
        c = Image.new("RGBA", (W, H), (8, 14, 40, 255)); dd = ImageDraw.Draw(c)
        for r in range(1100, 0, -40): dd.ellipse([W / 2 - r, 820 - r, W / 2 + r, 820 + r], fill=(12 + (1100 - r) // 25, 30 + (1100 - r) // 18, 90 + (1100 - r) // 12, 255))
    d = ImageDraw.Draw(c)
    # top kicker pill (outside the square crop, fine to lose)
    kick = f'{cfg.get("date", "")}  •  {cfg.get("kicker", "")}'.strip(" •")
    fk = fnt(kick, 52); kw = fk.getlength(kick) + 76
    d.rounded_rectangle([(W - kw) / 2, 150, (W + kw) / 2, 248], radius=49, fill=RED + (255,), outline="white", width=4)
    d.text(((W - kw) / 2 + 38, 162), kick, font=fk, fill="white")
    l1, num, l2 = cfg.get("l1", ""), cfg.get("num", ""), cfg.get("l2", "")
    if st == "bar":
        # yellow slab with black text, tilted sticker look
        slab = Image.new("RGBA", (W, 560)); sd = ImageDraw.Draw(slab)
        sd.rounded_rectangle([50, 40, W - 50, 520], radius=40, fill=Y_YEL + (255,), outline=(15, 15, 15), width=10)
        p1 = fit([(l1, fnt(l1, 140), (15, 15, 15))], W - 180)
        p2 = fit([(num, fnt(num, 200), RED), (l2, fnt(l2, 140), (15, 15, 15))], W - 180)
        text_line(sd, p1, 70, stroke=0); text_line(sd, p2, 250, stroke=0)
        slab = slab.rotate(-3, resample=Image.BICUBIC, expand=False)
        shadow_paste(c, slab, (0, 1060))
        if cfg.get("emoji"): shadow_paste(c, emoji(cfg["emoji"], 300), (W - 360, 820))
        if cfg.get("flag"): shadow_paste(c, flag_face(cfg["flag"], 150), (40, 780))
    else:
        if cfg.get("flag"):
            ff = flag_face(cfg["flag"], 230 if st == "face" else 170, worried=cfg.get("mood", "worried") == "worried")
            shadow_paste(c, ff, ((W - ff.width) // 2 - (0 if st == "face" else 200), 470 if st == "face" else 520))
        if cfg.get("emoji"):
            e = emoji(cfg["emoji"], 330 if st == "face" else 300)
            shadow_paste(c, e, (W // 2 + (150 if st == "face" else 60), 520 if st == "face" else 540))
        if cfg.get("arrow"): arrow(d, W - 150, 700, 260, up=cfg["arrow"] == "up")
        d = ImageDraw.Draw(c)
        p1 = fit([(l1, fnt(l1, 175), WHITE)], W - 80)
        p2 = fit([(num, fnt(num, 250), Y_YEL), (l2, fnt(l2, 175), WHITE)], W - 60)
        text_line(d, p1, 1060); text_line(d, p2, 1270)
    # brand
    fb = font("black", 54); bt = "THE DAILY BRIEF"; bw = fb.getlength(bt)
    d.rounded_rectangle([(W - bw) / 2 - 30, 1640, (W + bw) / 2 + 30, 1725], radius=18, fill=(0, 0, 0, 150))
    d.text(((W - bw) / 2, 1652), bt, font=fb, fill="white")
    c.convert("RGB").save(cfg["out"], quality=92)
    return cfg["out"]

if __name__ == "__main__":
    print(make(json.load(open(sys.argv[1]))))
