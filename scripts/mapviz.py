"""Glowing dot-matrix world map with camera moves, neon arcs and pulsing pins.

MapScene(spec, color, size=(PW, PH)).render(t) -> RGB uint8 array (PH, PW, 3)

spec (from a story's "map" field):
  {"focus": [lon, lat],               # optional; default = centre of pins/arcs
   "zoom": "world" | "region" | "country",
   "highlight": ["India", "EU", ...], # country names (Natural Earth), "EU" expands to the 27 members
   "pins": [[lon, lat, "Label"], ...],
   "arcs": [[[lon, lat], [lon, lat]], ...]}
"""
import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
K = 24.0                     # px per degree in the master image
LAT_TOP, LAT_BOT = 84.0, -58.0
STEP = 0.4
BASE_DOT = (60, 74, 122)     # RGB of ordinary land dots
FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"

EU = ["Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia", "Denmark", "Estonia", "Finland",
      "France", "Germany", "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg",
      "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden"]
ALIASES = {"USA": "United States of America", "US": "United States of America", "UK": "United Kingdom",
           "Czech Republic": "Czechia", "Russia": "Russia", "UAE": "United Arab Emirates"}
ZOOM = {"world": 3.2, "region": 8.5, "country": 18.0, "city": 30.0}

_cache = {}


def _data():
    if "dots" not in _cache:
        z = np.load(os.path.join(HERE, "worlddots.npz"))
        _cache["dots"] = (z["lon"], z["lat"], z["cid"], [str(n) for n in z["names"]])
    return _cache["dots"]


def _xy(lon, lat):
    return (np.asarray(lon) + 180.0) * K, (LAT_TOP - np.asarray(lat)) * K


def _master(highlight_ids, color):
    """Big RGB image of the dot map with highlighted countries coloured, plus a mip pyramid."""
    lon, lat, cid, _ = _data()
    W, H = int(360 * K), int((LAT_TOP - LAT_BOT) * K)
    key = ("base",)
    if key not in _cache:
        img = np.zeros((H, W, 3), np.uint8)
        xs, ys = _xy(lon, lat)
        r = max(1, int(STEP * K * 0.30))
        for x, y in zip(xs.astype(int), ys.astype(int)):
            cv2.circle(img, (x, y), r, BASE_DOT[::-1], -1, cv2.LINE_AA)
        _cache[key] = img
    img = _cache[key].copy()
    if highlight_ids:
        m = np.isin(cid, list(highlight_ids))
        xs, ys = _xy(lon[m], lat[m])
        r = max(1, int(STEP * K * 0.36))
        bgr = tuple(int(c) for c in color[::-1])
        for x, y in zip(xs.astype(int), ys.astype(int)):
            cv2.circle(img, (x, y), r, bgr, -1, cv2.LINE_AA)
    pyr = [img]
    for _ in range(4):
        pyr.append(cv2.resize(pyr[-1], (pyr[-1].shape[1] // 2, pyr[-1].shape[0] // 2), interpolation=cv2.INTER_AREA))
    return pyr


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


class MapScene:
    def __init__(self, spec, color, size=(960, 470), label_font=None):
        self.PW, self.PH = size
        self.color = tuple(color)
        lon, lat, cid, names = _data()
        want = []
        for n in spec.get("highlight", []):
            want += EU if n == "EU" else [ALIASES.get(n, n)]
        self.hids = {i for i, n in enumerate(names) if n in want}
        self.pins = [tuple(p) for p in spec.get("pins", [])]
        self.arcs = [(tuple(a[0]), tuple(a[1])) for a in spec.get("arcs", [])]
        pts = [(p[0], p[1]) for p in self.pins] + [q for a in self.arcs for q in a]
        if spec.get("focus"):
            self.focus = tuple(spec["focus"])
        elif pts:
            self.focus = (float(np.mean([p[0] for p in pts])), float(np.mean([p[1] for p in pts])))
        elif self.hids:
            m = np.isin(cid, list(self.hids))
            self.focus = (float(lon[m].mean()), float(lat[m].mean()))
        else:
            self.focus = (40.0, 20.0)
        kz = ZOOM.get(spec.get("zoom", "region"), 8.5)
        if spec.get("zoom", "region") == "country" and self.hids:  # fit the whole highlighted country
            m = np.isin(cid, list(self.hids))
            dl = float(lon[m].max() - lon[m].min()); dt = float(lat[m].max() - lat[m].min())
            kz = min(kz, self.PW * 0.85 / max(dl, 1), self.PH * 0.9 / max(dt, 1))
            if not spec.get("focus"):
                self.focus = (float((lon[m].max() + lon[m].min()) / 2), float((lat[m].max() + lat[m].min()) / 2))
        if len(pts) >= 2:  # fit all points
            dl = max(p[0] for p in pts) - min(p[0] for p in pts)
            dt = max(p[1] for p in pts) - min(p[1] for p in pts)
            kz = min(kz, self.PW * 0.62 / max(dl, 1), self.PH * 0.55 / max(dt, 1))
        self.k_end = max(2.9, kz)
        self.pyr = _master(self.hids, self.color)
        self.font = (ImageFont.truetype(label_font, 28, layout_engine=ImageFont.Layout.RAQM) if label_font
                     else ImageFont.truetype(FONT, 26))

    def camera(self, t):
        e = _ease((t - 0.05) / 1.5)
        k0, k1 = 2.9, self.k_end
        k = float(np.exp(np.log(k0) + (np.log(k1) - np.log(k0)) * e)) * (1 + 0.012 * max(0, t - 1.5))
        c0 = (55.0, 22.0)
        lon = c0[0] + (self.focus[0] - c0[0]) * e
        lat = c0[1] + (self.focus[1] - c0[1]) * e
        return lon, lat, k

    def proj(self, lon, lat, cam):
        clon, clat, k = cam
        return (lon - clon) * k + self.PW / 2, -(lat - clat) * k + self.PH / 2

    def render(self, t):
        PW, PH = self.PW, self.PH
        cam = self.camera(t)
        clon, clat, k = cam
        s = K / k                                   # master px per panel px
        lvl = int(max(0, min(len(self.pyr) - 1, np.floor(np.log2(max(s, 1.0))))))
        src = self.pyr[lvl]; sc = s / (2 ** lvl)
        cx, cy = (clon + 180) * K / (2 ** lvl), (LAT_TOP - clat) * K / (2 ** lvl)
        M = np.float32([[sc, 0, cx - PW / 2 * sc], [0, sc, cy - PH / 2 * sc]])
        panel = cv2.warpAffine(src, M, (PW, PH), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
        over = np.zeros_like(panel)
        bgr = tuple(int(c) for c in self.color[::-1])
        # arcs: draw-on after the camera lands, comet head, then gentle flow
        for ai, (a, b) in enumerate(self.arcs):
            p = _ease((t - 1.1 - ai * 0.25) / 1.1)
            if p <= 0:
                continue
            n = 64
            u = np.linspace(0, 1, n)
            lon_ = a[0] + (b[0] - a[0]) * u
            dist = np.hypot(b[0] - a[0], b[1] - a[1])
            lat_ = a[1] + (b[1] - a[1]) * u + np.sin(np.pi * u) * dist * 0.28
            xs, ys = self.proj(lon_, lat_, cam)
            m = max(2, int(n * p))
            pts = np.stack([xs[:m], ys[:m]], 1).astype(np.int32)
            cv2.polylines(over, [pts], False, bgr, 4, cv2.LINE_AA)
            cv2.polylines(over, [pts], False, (255, 255, 255), 1, cv2.LINE_AA)
            # travelling light along the finished arc
            q = (t * 0.6 + ai * 0.3) % 1.0 if p >= 1 else p
            j = min(n - 1, int(q * (n - 1)))
            cv2.circle(over, (int(xs[j]), int(ys[j])), 7, (255, 255, 255), -1, cv2.LINE_AA)
        # pins: drop in, then pulse
        for pi, (lo, la, *_) in enumerate(self.pins):
            p = _ease((t - 0.9 - pi * 0.2) / 0.4)
            if p <= 0:
                continue
            x, y = self.proj(lo, la, cam)
            x, y = int(x), int(y - 30 * (1 - p))
            for kk in range(2):
                ph = (t * 0.9 + kk * 0.5) % 1.0
                rr = int(12 + 55 * ph)
                col = tuple(int(c * (1 - ph)) for c in bgr)
                cv2.circle(over, (x, y), rr, col, 3, cv2.LINE_AA)
            cv2.circle(over, (x, y), 11, bgr, -1, cv2.LINE_AA)
            cv2.circle(over, (x, y), 5, (255, 255, 255), -1, cv2.LINE_AA)
        # bloom
        small = cv2.resize(cv2.add(panel, over), (PW // 4, PH // 4), interpolation=cv2.INTER_AREA)
        glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (PW, PH), interpolation=cv2.INTER_LINEAR)
        out = cv2.add(cv2.add(panel, over), cv2.convertScaleAbs(glow, alpha=1.1))
        # scanning light sweep across the map
        sw = int(((t * 0.35) % 1.4 - 0.2) * PW)
        if -200 < sw < PW + 200:
            xs = np.arange(PW)
            band = np.clip(1 - np.abs(xs - sw) / 140, 0, 1) ** 2 * 38
            out = cv2.add(out, np.repeat(np.repeat(band[None, :, None], PH, 0), 3, 2).astype(np.uint8))
        out = out[:, :, ::-1].copy()  # to RGB
        # labels with PIL
        if self.pins:
            im = Image.fromarray(out); d = ImageDraw.Draw(im, "RGBA")
            for pi, (lo, la, *lab) in enumerate(self.pins):
                p = _ease((t - 1.2 - pi * 0.2) / 0.35)
                if p <= 0 or not lab or not lab[0]:
                    continue
                x, y = self.proj(lo, la, cam)
                tw = self.font.getlength(lab[0])
                bx = int(x + 24) if x + 24 + tw + 28 < PW else int(x - 24 - tw - 28)
                by = int(y - 22)
                d.rounded_rectangle([bx, by, bx + tw + 28, by + 44], radius=22, fill=(8, 12, 30, int(220 * p)),
                                    outline=self.color + (int(255 * p),), width=2)
                d.text((bx + 14, by + 7), lab[0], font=self.font, fill=(255, 255, 255, int(255 * p)))
            out = np.asarray(im)
        # vignette so the panel melts into the background
        return out


def panel_mask(PW, PH, radius=36):
    """Soft rounded-rectangle alpha mask (uint8) for compositing the panel."""
    m = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, PW - 1, PH - 1], radius=radius, fill=255)
    a = np.asarray(m).astype(np.float32)
    yy, xx = np.mgrid[0:PH, 0:PW]
    edge = np.minimum.reduce([xx, PW - 1 - xx, yy, PH - 1 - yy]).astype(np.float32)
    a *= np.clip(edge / 40.0, 0, 1)
    return a.astype(np.uint8)


if __name__ == "__main__":
    import sys, time
    spec = {"highlight": ["India", "EU"], "arcs": [[[78.9, 22.0], [4.35, 50.85]]],
            "pins": [[77.2, 28.6, "New Delhi"], [4.35, 50.85, "Brussels"]], "zoom": "region"}
    ms = MapScene(spec, (255, 153, 51))
    t0 = time.time()
    frames = [ms.render(tt) for tt in (0.3, 1.0, 1.8, 3.0)]
    print("per frame", (time.time() - t0) / 4)
    sheet = np.concatenate([np.concatenate(frames[:2], 1), np.concatenate(frames[2:], 1)], 0)
    Image.fromarray(sheet).save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/map.png")
