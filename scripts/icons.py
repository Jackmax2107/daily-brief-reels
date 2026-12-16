"""Animated topic icons for The Daily Brief reels.

draw_icon(kind, size, t, color) -> RGBA image (size x size), animated by time t (seconds).
Each icon is a white line drawing inside a dark disc with a coloured ring; drawn at 2x and
downscaled for smooth edges.
"""
import math
from PIL import Image, ImageDraw

WHITE = (245, 247, 252, 255)
DARK = (14, 20, 46, 235)

KINDS = ["trade", "economy", "polity", "court", "defence", "environment", "science", "space",
         "health", "disaster", "diplomacy", "security", "election", "energy", "infrastructure"]

# keyword -> icon, used when a story has no explicit "icon"
_KEYWORDS = [
    ("trade", ["trade", "tariff", "export", "import", "fta"]),
    ("economy", ["econom", "gdp", "inflation", "market", "rbi", "bank", "budget", "finance", "tax", "jobs"]),
    ("court", ["court", "legal", "law", "judic", "justice", "verdict"]),
    ("polity", ["polity", "parliament", "govern", "policy", "bill", "scheme", "constitution", "state"]),
    ("election", ["election", "vote", "poll"]),
    ("defence", ["defence", "defense", "military", "army", "navy"]),
    ("environment", ["environment", "climate", "wildlife", "forest", "pollution", "cop"]),
    ("space", ["space", "isro", "nasa", "satellite", "moon", "rocket"]),
    ("science", ["science", "tech", "ai", "research", "innovation"]),
    ("health", ["health", "disease", "vaccine", "medical", "ebola", "who"]),
    ("disaster", ["disaster", "flood", "quake", "cyclone", "accident", "blast", "fire"]),
    ("energy", ["energy", "power", "oil", "solar", "nuclear", "fuel"]),
    ("infrastructure", ["infra", "rail", "road", "port", "metro", "airport"]),
    ("security", ["conflict", "war", "security", "terror", "border", "strike"]),
    ("diplomacy", ["g20", "un", "summit", "diplom", "world", "relations", "asia", "europe"]),
]


def pick_icon(tag, explicit=None):
    if explicit in KINDS:
        return explicit
    low = tag.lower()
    for kind, words in _KEYWORDS:
        if any(w in low for w in words):
            return kind
    return "diplomacy"


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def draw_icon(kind, size, t, color):
    S = size * 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = S / 2
    lw = max(4, int(S * 0.035))
    col = tuple(color) + (255,)
    # disc + ring (ring pulses gently)
    ring = int(S * 0.03 + S * 0.01 * (0.5 + 0.5 * math.sin(t * 3)))
    d.ellipse([0, 0, S - 1, S - 1], fill=DARK)
    d.ellipse([ring // 2, ring // 2, S - 1 - ring // 2, S - 1 - ring // 2], outline=col, width=ring)
    r = S * 0.30  # drawing radius

    def L(pts, w=lw, fill=WHITE):
        d.line([(c + x * r, c + y * r) for x, y in pts], fill=fill, width=w, joint="curve")

    def C(x, y, rr, w=lw, fill=None, outline=WHITE):
        d.ellipse([c + (x - rr) * r, c + (y - rr) * r, c + (x + rr) * r, c + (y + rr) * r],
                  fill=fill, outline=outline, width=w)

    p = _ease(t / 0.9)  # draw-on progress
    if kind == "trade":
        off = (t * 0.8) % 1.0
        for k in range(2):
            o = (off + k * 0.5) % 1.0
            x0 = -1 + 2 * o
            L([(x0 - 0.35, -0.35), (x0 + 0.35, -0.35)], fill=col)
            L([(x0 + 0.15, -0.55), (x0 + 0.35, -0.35), (x0 + 0.15, -0.15)], fill=col)
            x1 = 1 - 2 * o
            L([(x1 + 0.35, 0.35), (x1 - 0.35, 0.35)])
            L([(x1 - 0.15, 0.15), (x1 - 0.35, 0.35), (x1 - 0.15, 0.55)])
        # mask outside the disc area
        m = Image.new("L", (S, S), 0)
        ImageDraw.Draw(m).ellipse([ring, ring, S - ring, S - ring], fill=255)
        bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        bg.paste(im, (0, 0), m)
        d2 = ImageDraw.Draw(bg)
        d2.ellipse([ring // 2, ring // 2, S - 1 - ring // 2, S - 1 - ring // 2], outline=col, width=ring)
        im = bg
    elif kind == "economy":
        hs = [0.35, 0.6, 0.45, 0.85]
        for k, h in enumerate(hs):
            g = _ease((t - k * 0.12) / 0.5) * (0.9 + 0.1 * math.sin(t * 2 + k))
            x = -0.75 + k * 0.45
            d.rectangle([c + x * r, c + (0.8 - 1.4 * h * g) * r, c + (x + 0.3) * r, c + 0.8 * r], fill=WHITE)
        pts = [(-0.85, 0.2), (-0.35, -0.05), (0.1, 0.1), (0.75, -0.7)]
        n = max(2, int(len(pts) * p + 1))
        L(pts[:n], fill=col)
        if p > 0.95:
            L([(0.45, -0.72), (0.78, -0.73), (0.76, -0.4)], fill=col)
    elif kind == "polity":
        L([(-0.85, -0.25), (0, -0.75), (0.85, -0.25), (-0.85, -0.25)])
        for k in range(4):
            x = -0.6 + k * 0.4
            h = _ease((t - k * 0.1) / 0.5)
            L([(x, -0.15), (x, -0.15 + 0.85 * h)])
        L([(-0.9, 0.75), (0.9, 0.75)])
        wave = math.sin(t * 5) * 0.06
        L([(0, -0.75), (0, -1.05)])
        d.polygon([(c, c - 1.05 * r), (c + 0.4 * r, c + (-0.97 + wave) * r), (c, c - 0.88 * r)], fill=col)
    elif kind == "court":
        a = math.sin(t * 2.2) * 0.18
        L([(0, -0.8), (0, 0.75)])
        L([(-0.45, 0.75), (0.45, 0.75)])
        lx, ly = -0.75 * math.cos(a), -0.5 - 0.75 * math.sin(a)
        rx, ry = 0.75 * math.cos(a), -0.5 + 0.75 * math.sin(a)
        L([(lx, ly), (rx, ry)])
        for (x, y) in [(lx, ly), (rx, ry)]:
            L([(x, y), (x - 0.25, y + 0.45)], w=lw // 2)
            L([(x, y), (x + 0.25, y + 0.45)], w=lw // 2)
            d.chord([c + (x - 0.3) * r, c + (y + 0.25) * r, c + (x + 0.3) * r, c + (y + 0.65) * r], 0, 180, fill=col)
    elif kind == "defence":
        s = 1 + 0.05 * math.sin(t * 4)
        pts = [(0, -0.85), (0.7, -0.55), (0.6, 0.3), (0, 0.85), (-0.6, 0.3), (-0.7, -0.55), (0, -0.85)]
        L([(x * s, y * s) for x, y in pts])
        star = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5 + t * 0.5
            rr = 0.38 if k % 2 == 0 else 0.16
            star.append((c + rr * math.cos(ang) * r, c + rr * math.sin(ang) * r))
        d.polygon(star, fill=col)
    elif kind == "environment":
        a = math.sin(t * 2) * 0.15
        ca, sa = math.cos(a), math.sin(a)
        def rot(x, y): return (x * ca - y * sa, x * sa + y * ca)
        leaf = [rot(0.6 * math.sin(u) * (1 if k == 0 else -1), -0.8 + 1.6 * (u / math.pi))
                for k in range(2) for u in ([i * math.pi / 20 for i in range(21)] if k == 0 else [math.pi - i * math.pi / 20 for i in range(21)])]
        d.polygon([(c + x * r, c + y * r) for x, y in leaf], fill=col)
        L([rot(0, -0.6), rot(0, 0.95)], w=lw)
        for k in range(3):
            y = -0.3 + k * 0.3
            L([rot(0, y), rot(0.3, y - 0.2)], w=lw // 2)
            L([rot(0, y), rot(-0.3, y - 0.2)], w=lw // 2)
    elif kind == "science":
        C(0, 0, 0.13, fill=col, outline=col)
        for k in range(3):
            ang = k * math.pi / 3
            ca, sa = math.cos(ang), math.sin(ang)
            pts = []
            for i in range(41):
                u = i * 2 * math.pi / 40
                x, y = 0.85 * math.cos(u), 0.32 * math.sin(u)
                pts.append((x * ca - y * sa, x * sa + y * ca))
            L(pts, w=lw // 2 + 1)
            u = t * 3 + k * 2
            x, y = 0.85 * math.cos(u), 0.32 * math.sin(u)
            C(x * ca - y * sa, x * sa + y * ca, 0.08, fill=WHITE, outline=WHITE)
    elif kind == "space":
        y = 0.15 - (t * 0.35) % 0.3 - 0.15
        body = [(0, -0.85 + y), (0.28, -0.4 + y), (0.28, 0.35 + y), (-0.28, 0.35 + y), (-0.28, -0.4 + y)]
        d.polygon([(c + x * r, c + yy * r) for x, yy in body], fill=WHITE)
        C(0, -0.25 + y, 0.12, fill=col, outline=col)
        d.polygon([(c - 0.28 * r, c + (0.05 + y) * r), (c - 0.55 * r, c + (0.5 + y) * r), (c - 0.28 * r, c + (0.35 + y) * r)], fill=WHITE)
        d.polygon([(c + 0.28 * r, c + (0.05 + y) * r), (c + 0.55 * r, c + (0.5 + y) * r), (c + 0.28 * r, c + (0.35 + y) * r)], fill=WHITE)
        fl = 0.35 + 0.2 * abs(math.sin(t * 18))
        d.polygon([(c - 0.18 * r, c + (0.38 + y) * r), (c, c + (0.38 + fl + y) * r), (c + 0.18 * r, c + (0.38 + y) * r)], fill=col)
    elif kind == "health":
        off = (t * 0.9) % 1.0
        base = [(-1.2, 0.1), (-0.5, 0.1), (-0.35, -0.2), (-0.2, 0.1), (-0.05, -0.65), (0.15, 0.55), (0.3, 0.1), (1.2, 0.1)]
        L([(x + 1.0 - 2 * off, y) if False else (x, y) for x, y in base], fill=col)
        hx = -0.9 + 1.8 * off
        C(hx, 0.1, 0.07, fill=WHITE, outline=WHITE)
        L([(0, -0.95), (0, -0.65)]); L([(-0.15, -0.8), (0.15, -0.8)])
    elif kind == "disaster":
        L([(0, -0.8), (0.85, 0.65), (-0.85, 0.65), (0, -0.8)])
        if (t * 2.5) % 1 < 0.75:
            L([(0, -0.3), (0, 0.2)], fill=col, w=lw + 4)
            C(0, 0.42, 0.06, fill=col, outline=col)
    elif kind == "security":
        C(0, 0, 0.85, w=lw // 2)
        C(0, 0, 0.5, w=lw // 2)
        a = t * 2.4
        L([(0, 0), (0.85 * math.cos(a), 0.85 * math.sin(a))], fill=col, w=lw)
        for k in range(1, 8):
            aa = a - k * 0.08
            L([(0, 0), (0.85 * math.cos(aa), 0.85 * math.sin(aa))], fill=tuple(color) + (int(120 - k * 15),), w=lw)
        if (t * 1.3) % 1 < 0.5:
            C(0.35, -0.3, 0.07, fill=WHITE, outline=WHITE)
    elif kind == "election":
        L([(-0.65, -0.1), (0.65, -0.1), (0.65, 0.8), (-0.65, 0.8), (-0.65, -0.1)])
        L([(-0.3, -0.1), (0.3, -0.1)], fill=col, w=lw + 2)
        drop = (t * 0.8) % 1.0
        y = -0.95 + 0.9 * _ease(drop)
        d.rectangle([c - 0.22 * r, c + (y - 0.25) * r, c + 0.22 * r, c + y * r], fill=WHITE)
        L([(-0.1, y - 0.12), (0, y - 0.05), (0.15, y - 0.2)], fill=col, w=lw // 2 + 1)
    elif kind == "energy":
        g = 0.75 + 0.25 * abs(math.sin(t * 6))
        bolt = [(0.15, -0.9), (-0.45, 0.1), (-0.02, 0.1), (-0.2, 0.9), (0.45, -0.15), (0.02, -0.15)]
        d.polygon([(c + x * r * g, c + y * r * g) for x, y in bolt], fill=col)
    elif kind == "infrastructure":
        L([(-0.9, 0.55), (0.9, 0.55)])
        for k in range(5):
            x = -0.8 + k * 0.4
            L([(x, 0.55), (x, 0.25)], w=lw // 2)
        arch = [(-0.9 + 1.8 * i / 20, 0.25 - 0.75 * math.sin(math.pi * i / 20)) for i in range(21)]
        n = max(2, int(21 * p))
        L(arch[:n], fill=col)
        cx = -0.9 + 1.8 * ((t * 0.4) % 1.0)
        d.rectangle([c + (cx - 0.15) * r, c + 0.35 * r, c + (cx + 0.15) * r, c + 0.5 * r], fill=WHITE)
    else:  # diplomacy: rotating globe
        C(0, 0, 0.85)
        L([(-0.85, 0), (0.85, 0)], w=lw // 2)
        for k in range(3):
            ph = (t * 0.6 + k / 3) % 1.0
            w_ = abs(math.cos(ph * math.pi)) * 0.85
            if w_ > 0.03:
                d.ellipse([c - w_ * r, c - 0.85 * r, c + w_ * r, c + 0.85 * r], outline=col, width=lw // 2 + 1)
        for yy in (-0.45, 0.45):
            ww = math.sqrt(0.85 ** 2 - yy ** 2)
            L([(-ww, yy), (ww, yy)], w=lw // 2)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":  # contact sheet for checking
    import sys
    sheet = Image.new("RGB", (len(KINDS) * 170, 340), (10, 14, 36))
    for i, k in enumerate(KINDS):
        for j, tt in enumerate((0.4, 1.7)):
            ic = draw_icon(k, 150, tt, (255, 153, 51) if i % 2 == 0 else (38, 214, 196))
            sheet.paste(ic, (10 + i * 170, 10 + j * 170), ic)
    sheet.save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/icons.png")
