"""Animatsiyali yozuvlardan Premium emoji va stiker yasaydigan Telegram bot."""
import asyncio
import colorsys
import io
import logging
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)   # aks holda token logga tushadi
log = logging.getLogger("yozuv-bot")

HERE = os.path.dirname(os.path.abspath(__file__))
FPS, N = 30, 60                    # 2 soniyalik aylanma animatsiya
MAX_LEN = 24
CYR = "ЁёЎўҚқҒғҲҳ№"
_zip = None
_fonts = {}


def data(name):
    global _zip
    if _zip is None:
        _zip = zipfile.ZipFile(os.path.join(HERE, "data.zip"))
    return _zip.read(name)


def font(name, size):
    key = (name, size)
    if key not in _fonts:
        if len(_fonts) > 60:
            _fonts.clear()
        _fonts[key] = ImageFont.truetype(io.BytesIO(data(name)), size)
    return _fonts[key]


# ================================================================ uslublar
# font, fill, ol: tashqi chiziq (qalinlik, rang), ex: soya rangi, fx: bezak, move: harakat
STYLES = [
    dict(name="Qish", emo="❄️", font="script.otf", fill=("v", "#ffffff", "#a5ecff", "#4fc3f7"), ex="#0f3d7a", fx="snow", cap=1),
    dict(name="Oltin", emo="⭐", font="script.otf", fill=("v", "#fff6c2", "#ffcf3f", "#e58a00", "#ffd95e"), ex="#5e2a00", fx="spark"),
    dict(name="Olov", emo="🔥", font="anton.ttf", fill=("v", "#fff27a", "#ffa21f", "#f0330f"), ol=(.045, "#7a0c00"), ex="#3a0500", fx="fire"),
    dict(name="Neon", emo="💜", font="mont.ttf", fill=("v", "#ff8df4", "#ff3fd8"), ol=(.1, "#1a0838"), ex="#0c0320", fx="neon", move="none"),
    dict(name="Sevgi", emo="💖", font="script.otf", fill=("v", "#ffe0f0", "#ff7ab8", "#f0287f"), ex="#7a0c48", fx="heart"),
    dict(name="Kamalak", emo="🌈", font="comic.ttf", fill=("rainbow",), ol=(.07, "#ffffff"), ex="#3b2a78", fx="spark"),
    dict(name="Konfet", emo="🍭", font="bitter.ttf", fill=("stripe", "#ffffff", "#ff2f4f"), ol=(.06, "#a3001f"), ex="#4d0010", fx="none"),
    dict(name="Shoh", emo="👑", font="bitter.ttf", fill=("v", "#d9a8ff", "#8a3ff0", "#5312b8"), ol=(.055, "#ffcc3d"), ex="#3a1a00", fx="crown"),
    dict(name="Kumush", emo="💎", font="fira.ttf", fill=("chrome",), ol=(.035, "#22324d"), ex="#0b1424", fx="spark"),
    dict(name="Bahor", emo="🌸", font="comic.ttf", fill=("v", "#e8ff9a", "#6fdc4a", "#1f9e46"), ol=(.05, "#0b5128"), ex="#06331a", fx="flower"),
    dict(name="Koinot", emo="🌌", font="mont.ttf", fill=("space",), ol=(.05, "#7ef0ff"), ex="#120a3a", fx="spark"),
    dict(name="Bayram", emo="🎉", font="comic.ttf", fill=("multi",), ol=(.07, "#ffffff"), ex="#26306b", fx="confetti", move="jump"),
]
LATIN_ONLY = {"script.otf", "comic.ttf", "anton.ttf"}


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def clean(text):
    for a in "ʻʼ`´‘’":
        text = text.replace(a, "'")
    for a in "“”«»":
        text = text.replace(a, '"')
    return " ".join(text.replace("—", "-").replace("–", "-").split())


def bad_chars(text):
    return sorted({c for c in text if not (32 <= ord(c) < 127 or 0x410 <= ord(c) <= 0x44F or c in CYR)})


def split_lines(text):
    if len(text) <= 11 or " " not in text:
        return [text]
    i = min((i for i, c in enumerate(text) if c == " "), key=lambda k: abs(k - len(text) / 2))
    return [text[:i], text[i + 1:]]


# ================================================================ kichik rasmlar
_spr = {}


def sprite(kind, size, color="#ffffff"):
    size = max(4, int(size))
    key = (kind, size, color)
    if key in _spr:
        return _spr[key]
    if len(_spr) > 900:
        _spr.clear()
    q = max(size * 4, 64)
    im = Image.new("RGBA", (q, q))
    d = ImageDraw.Draw(im)
    c, r = q / 2, q / 2 * .94
    col = rgb(color) + (255,)

    def pol(pts, f, k=1.0):
        d.polygon([(c + x * r * k, c + y * r * k) for x, y in pts], fill=f)

    if kind == "star":
        pol([((1 if k % 2 == 0 else .17) * math.sin(k * math.pi / 4), -(1 if k % 2 == 0 else .17) * math.cos(k * math.pi / 4)) for k in range(8)], col)
    elif kind == "heart":
        pts = [(16 * math.sin(a) ** 3 / 17, -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 17) for a in [k * math.pi / 40 for k in range(80)]]
        pol(pts, (255, 255, 255, 255))
        pol(pts, col, .8)
        d.ellipse((c - r * .52, c - r * .5, c - r * .24, c - r * .16), fill=(255, 255, 255, 170))
    elif kind == "flake":
        w = max(2, int(q * .075))
        for k in range(6):
            a = k * math.pi / 3
            x, y = math.sin(a), -math.cos(a)
            d.line((c, c, c + x * r * .92, c + y * r * .92), fill=col, width=w)
            for s in (-1, 1):
                b = a + s * .75
                d.line((c + x * r * .5, c + y * r * .5, c + x * r * .5 + math.sin(b) * r * .34, c + y * r * .5 - math.cos(b) * r * .34), fill=col, width=w)
    elif kind == "dot":
        d.ellipse((q * .12, q * .12, q * .88, q * .88), fill=col)
    elif kind == "flame":
        for f, k, dy in ((color, 1, 0), ("#ffa31a", .7, .22), ("#fff3a0", .4, .42)):
            pts = [(0, -1), (.32, -.45), (.62, .1), (.6, .55), (.3, .92), (0, 1), (-.3, .92), (-.6, .55), (-.62, .1), (-.3, -.3)]
            d.polygon([(c + x * r * k, c + (y * k + dy) * r) for x, y in pts], fill=rgb(f) + (255,))
        im = im.filter(ImageFilter.GaussianBlur(q * .03))
    elif kind == "flower":
        for k in range(5):
            a = k * math.tau / 5
            x, y = c + math.sin(a) * r * .55, c - math.cos(a) * r * .55
            for g, f in ((.45, (150, 20, 90, 255)), (.39, col)):
                d.ellipse((x - r * g, y - r * g, x + r * g, y + r * g), fill=f)
        d.ellipse((c - r * .28, c - r * .28, c + r * .28, c + r * .28), fill=(255, 214, 60, 255))
    elif kind == "rect":
        d.rectangle((q * .3, q * .12, q * .7, q * .88), fill=col)
    elif kind == "crown":
        pts = [(-.95, -.35), (-.5, .08), (0, -.75), (.5, .08), (.95, -.35), (.75, .7), (-.75, .7)]
        pol(pts, (110, 58, 0, 255))
        d.polygon([(c + x * r * .82, c + y * r * .82 + r * .03) for x, y in pts], fill=(255, 205, 52, 255))
        for x, y, f in ((-.92, -.42, "#ff4d6d"), (0, -.8, "#4db8ff"), (.92, -.42, "#ff4d6d")):
            d.ellipse((c + x * r * .9 - r * .13, c + y * r * .9 - r * .13, c + x * r * .9 + r * .13, c + y * r * .9 + r * .13), fill=rgb(f) + (255,), outline=(110, 58, 0, 255), width=max(1, q // 40))
        d.rectangle((c - r * .58, c + r * .34, c + r * .58, c + r * .46), fill=(240, 140, 10, 255))
    _spr[key] = im.resize((size, size), Image.LANCZOS)
    return _spr[key]


def stamp(im, sp, x, y, rot=0.0, op=1.0):
    if op <= .03:
        return
    if rot:
        sp = sp.rotate(rot, Image.BICUBIC, expand=True)
    if op < 1:
        sp = sp.copy()
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * op)))
    x, y = int(x - sp.width / 2), int(y - sp.height / 2)
    sx, sy = max(0, -x), max(0, -y)
    if sx < sp.width and sy < sp.height and x < im.width and y < im.height:
        im.alpha_composite(sp, (max(0, x), max(0, y)), (sx, sy))


# ================================================================ yozuvni chizish
class Lettering:
    """Bitta yozuvning kadrlarini chizadi. Balandlik berilmasa, o'zi hisoblaydi."""

    def __init__(self, text, style, width, height=None, lines=None):
        s = self.s = STYLES[style]
        self.lines = lines or split_lines(text)
        self.fname = "fira.ttf" if s["font"] in LATIN_ONLY and any(ord(c) > 126 for c in text) else s["font"]
        self.script = self.fname == "script.otf"
        self.base = .028 if self.script else .012          # harfni sal qalinlashtirish
        self.olw = s.get("ol", (0, None))[0]
        fx = s["fx"]
        self.pad = dict(l=.1, r=.15, t=.18, b=.17)          # shrift o'lchamiga nisbatan
        if fx in ("fire", "crown"):
            self.pad["t"] = .5 if fx == "crown" else .34
        if fx in ("snow", "heart", "flower", "confetti"):
            self.pad.update(l=.17, r=.2, t=.24, b=.2)
        if s.get("move") == "none":
            self.pad.update(t=.16, b=.16)
        g, bb = self._layout(200)
        k = 200
        w, h = (bb[2] - bb[0]) / k, (bb[3] - bb[1]) / k
        fw, fh = w + self.pad["l"] + self.pad["r"], h + self.pad["t"] + self.pad["b"]
        fs = max(8, int(min(width / fw, (height or 512) / fh)))
        g, bb = self._layout(fs)
        self.fs, self.W = fs, width
        self.H = height or min(512, int((bb[3] - bb[1]) + (self.pad["t"] + self.pad["b"]) * fs + 1) // 2 * 2)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        ox = int((self.W - bw - (self.pad["l"] + self.pad["r"]) * fs) / 2 + self.pad["l"] * fs - bb[0])
        oy = int((self.H - bh - (self.pad["t"] + self.pad["b"]) * fs) / 2 + self.pad["t"] * fs - bb[1])
        self.box = (bb[0] + ox, bb[1] + oy, bb[2] + ox, bb[3] + oy)
        depth = max(2, round(fs * .055))
        self.parts = []
        for face, outer, order in g:
            b = outer.getbbox()
            size = (b[2] - b[0] + depth + 6, b[3] - b[1] + depth + 6)
            f, o = Image.new("L", size), Image.new("L", size)
            f.paste(face.crop(b), (3, 3))
            o.paste(outer.crop(b), (3, 3))
            e = o
            for i in range(1, depth + 1):
                e = ImageChops.lighter(e, ImageChops.offset(o, int(i * .6), i))
            if fs > 45:
                e = e.filter(ImageFilter.MaxFilter(3))
            self.parts.append((f, o, e, b[0] + ox - 3, b[1] + oy - 3, order))
        self.last = max(p[5] for p in self.parts) + 1
        self._prepare(text)

    def _layout(self, fs):
        f = font(self.fname, fs)
        st = max(0, round(fs * self.base))
        ol = max(1, round(fs * self.olw)) if self.olw else 0
        gap = fs * (.01 if self.script else self.olw * .7 + .012)
        lh = fs * (.9 if self.script else 1.08)
        widths = [f.getlength(l) + gap * len(l) for l in self.lines]
        m = int(fs * .6)
        size = (int(max(widths)) + 2 * m, int(lh * len(self.lines)) + 2 * m)
        out = []
        allb = None
        for j, l in enumerate(self.lines):
            x0 = (size[0] - widths[j]) / 2
            for i, ch in enumerate(l):
                if ch == " ":
                    continue
                masks = []
                for w in {st, st + ol}:
                    im = Image.new("L", size)
                    ImageDraw.Draw(im).text((x0 + f.getlength(l[:i]) + i * gap, m + lh * (j + .86)), ch, font=f, fill=255, anchor="ls", stroke_width=w)
                    masks.append((w, im))
                masks.sort(key=lambda a: a[0])
                b = masks[-1][1].getbbox()
                if not b:
                    continue
                out.append((masks[0][1], masks[-1][1], i + 2 * j))
                allb = b if allb is None else (min(allb[0], b[0]), min(allb[1], b[1]), max(allb[2], b[2]), max(allb[3], b[3]))
        return out, allb

    # ---- rang va bezaklar
    def _vgrad(self, cols, y0, y1, w=1):
        cols = [rgb(c) if isinstance(c, str) else c for c in cols]
        im = Image.new("RGB", (1, self.H))
        for y in range(self.H):
            t = min(.9999, max(0, (y - y0) / max(1, y1 - y0))) * (len(cols) - 1)
            a, b, k = cols[int(t)], cols[int(t) + 1], t % 1
            im.putpixel((0, y), tuple(int(p + (q - p) * k) for p, q in zip(a, b)))
        return im.resize((self.W, self.H))

    def _prepare(self, text):
        W, H, fs = self.W, self.H, self.fs
        r = random.Random(text + self.s["name"])
        kind = self.s["fill"][0]
        x0, y0, x1, y1 = self.box
        if kind == "v":
            n = len(self.lines)
            self.fill = self._vgrad(self.s["fill"][1:], y0, y1)
            if n > 1:
                mid = (y0 + y1) // 2
                self.fill.paste(self._vgrad(self.s["fill"][1:], y0, mid).crop((0, 0, W, mid)), (0, 0))
                self.fill.paste(self._vgrad(self.s["fill"][1:], mid, y1).crop((0, mid, W, H)), (0, mid))
        elif kind == "rainbow":
            row = Image.new("RGB", (W * 2, 1))
            for x in range(W * 2):
                row.putpixel((x, 0), tuple(int(v * 255) for v in colorsys.hsv_to_rgb((x / W) % 1, .72, 1)))
            self.fill = row.resize((W * 2, H))
        elif kind == "stripe":
            p = self.p = max(8, int(fs * .3))
            im = Image.new("RGB", (W + 2 * p + H, H), rgb(self.s["fill"][1]))
            d = ImageDraw.Draw(im)
            for x in range(-H, W + 2 * p + 2 * H, p):
                d.polygon([(x, 0), (x + p // 2, 0), (x + p // 2 - H // 2, H), (x - H // 2, H)], fill=rgb(self.s["fill"][2]))
            self.fill = im
        elif kind == "chrome":
            self.fill = self._vgrad(["#ffffff", "#c9d8ea", "#7d93b3", "#f7fbff", "#d5e2f2", "#8ea4c4", "#eef5ff"], y0, y1)
        elif kind == "space":
            im = self._vgrad(["#3b1d9e", "#7a28c9", "#d43f9e"], y0, y1).copy()
            blob = Image.new("L", (W, H))
            d = ImageDraw.Draw(blob)
            for _ in range(7):
                x, y, q = r.randrange(W), r.randint(y0, y1), fs * r.uniform(.15, .4)
                d.ellipse((x - q, y - q, x + q, y + q), fill=170)
            im.paste(Image.new("RGB", (W, H), (40, 120, 255)), (0, 0), blob.filter(ImageFilter.GaussianBlur(fs * .16)))
            d = ImageDraw.Draw(im)
            for _ in range(int(W * H / 420) + 12):
                x, y = r.randrange(W), r.randrange(H)
                q = r.choice((0, 0, 1)) if fs > 50 else 0
                d.ellipse((x, y, x + q, y + q), fill=(255, 255, 255))
            self.fill = im
        elif kind == "multi":
            pal = ["#ff4d5e", "#ff9f1c", "#ffd60a", "#3ddc68", "#2fb5ff", "#9b5cff", "#ff5fc4"]
            self.cols = [pal[i % len(pal)] for i in range(len(self.parts))]
        bw = max(6, fs * .3)
        band = Image.new("L", (W * 3, H))
        ImageDraw.Draw(band).polygon([(W * 1.5 - bw / 2, 0), (W * 1.5 + bw / 2, 0), (W * 1.5 + bw / 2 - H / 2, H), (W * 1.5 - bw / 2 - H / 2, H)], fill=185)
        self.band = band.filter(ImageFilter.GaussianBlur(max(2, fs * .08)))
        self.white = Image.new("RGB", (W, H), (255, 255, 255))
        count = min(16, 5 + len(self.parts))
        self.pts = []
        for i in range(400):
            if len(self.pts) >= count:
                break
            f, _, _, x, y, _ = r.choice(self.parts)
            px, py = r.randrange(f.width), r.randrange(f.height)
            if f.getpixel((px, py)) > 200 and all(math.hypot(x + px - a[0], y + py - a[1]) > fs * .2 for a in self.pts):
                self.pts.append((x + px, y + py, r.random(), r.uniform(.6, 1)))
        m = max(9, int(W / max(20, fs) * 3.2))
        self.rain = [((i + r.uniform(.15, .85)) / m * W, r.random(), r.uniform(.6, 1), r.choice((-1, 1))) for i in range(m)]

    def _merge(self, dst, m, x, y):
        b = (x, y, x + m.width, y + m.height)
        dst.paste(ImageChops.lighter(dst.crop(b), m), (x, y))

    def frame(self, t):
        W, H, fs, s = self.W, self.H, self.fs, self.s
        face, outer, back = (Image.new("L", (W, H)) for _ in range(3))
        ups = []
        move = s.get("move", "wave")
        for f, o, e, x, y, order in self.parts:
            up = 0
            if move == "wave":
                d = t * 1.25 - order / self.last * .6
                up = round(fs * .09 * math.sin(math.pi * d / .3)) if 0 < d < .3 else 0
            elif move == "jump":
                up = round(fs * .06 * (1 + math.sin(math.tau * (2 * t - order * .23))))
            ups.append(up)
            self._merge(back, e, x, y - up)
            self._merge(outer, o, x, y - up)
            self._merge(face, f, x, y - up)
        im = Image.new("RGBA", (W, H))
        self._fx(im, t, front=False)
        layer = Image.new("RGBA", (W, H), rgb(s["ex"]) + (0,))
        layer.putalpha(back)
        im.alpha_composite(layer)
        if self.olw:
            layer = Image.new("RGBA", (W, H), rgb(s["ol"][1]) + (0,))
            layer.putalpha(outer)
            im.alpha_composite(layer)
        kind = s["fill"][0]
        if kind == "rainbow":
            x = int(W * (1 - t)) % W
            col = self.fill.crop((x, 0, x + W, H))
        elif kind == "stripe":
            x = int(2 * self.p * (1 - t)) % (2 * self.p)
            col = self.fill.crop((x, 0, x + W, H))
        elif kind == "multi":
            col = Image.new("RGB", (W, H))
            for (f, o, e, x, y, _), up, c in zip(self.parts, ups, self.cols):
                col.paste(rgb(c), (x, y - up, x + f.width, y - up + f.height), o)
        else:
            col = self.fill
        k = max(1, round(fs * .02))
        edge = ImageChops.subtract(face, ImageChops.offset(face, k, 2 * k)).point(lambda v: v * 6 // 10)
        if s["fx"] == "neon":
            core = face.filter(ImageFilter.GaussianBlur(max(1, fs * .035))).point(lambda v: max(0, v - 165) * 2)
            b = .72 + .28 * math.sin(math.tau * 2 * t)
            if .60 < t < .64 or .68 < t < .70:
                b = .15
            col = Image.composite(self.white, col, core.point(lambda v: int(min(255, v * 1.4) * (.45 + .55 * b))))
            glow = outer.filter(ImageFilter.GaussianBlur(max(2, fs * .07))).point(lambda v: int(v * .85 * b))
            layer = Image.new("RGBA", (W, H), (255, 60, 220, 0))
            layer.putalpha(glow)
            under = layer
            under.alpha_composite(im)
            im = under
            inner = face.filter(ImageFilter.GaussianBlur(max(2, fs * .05))).point(lambda v: int(v * .8 * b))
            layer = Image.new("RGBA", (W, H), (255, 60, 220, 0))
            layer.putalpha(ImageChops.multiply(inner, outer))
            im.alpha_composite(layer)
        else:
            x = int(W * 1.5 - (-.25 + 1.8 * ((t - .45) % 1)) * W)
            col = Image.composite(self.white, col, ImageChops.lighter(self.band.crop((x, 0, x + W, H)), edge))
        im.alpha_composite(Image.merge("RGBA", (*col.split(), face)))
        if s.get("cap"):
            c = max(2, round(fs * .075))
            cap = ImageChops.subtract(face, ImageChops.offset(face, 0, c)).filter(ImageFilter.GaussianBlur(max(.6, fs * .012))).point(lambda v: min(255, max(0, v - 60) * 2))
            cap = ImageChops.offset(cap, 0, -max(1, c // 3))
            sh = Image.new("RGBA", (W, H), (70, 150, 215, 0))
            sh.putalpha(ImageChops.multiply(ImageChops.offset(cap, 0, max(1, c // 3)), face))
            im.alpha_composite(sh)
            sn = Image.new("RGBA", (W, H), (255, 255, 255, 0))
            sn.putalpha(cap)
            im.alpha_composite(sn)
        self._fx(im, t, front=True)
        return im

    def _fx(self, im, t, front):
        fx, fs, W, H = self.s["fx"], self.fs, self.W, self.H
        x0, y0, x1, y1 = self.box
        if front and fx in ("spark", "crown", "snow", "neon", "heart"):
            pts = self.pts if fx == "spark" else self.pts[:len(self.pts) // 2]
            if fx != "neon":
                for x, y, ph, z in pts:
                    v = (t + ph) % 1
                    if v < .4:
                        stamp(im, sprite("star", fs * .34 * z * math.sin(math.pi * v / .4)), x, y, 60 * v)
        if fx in ("snow", "confetti"):
            pal = ["#ff4d5e", "#ffd60a", "#3ddc68", "#2fb5ff", "#ff5fc4"]
            for i, (x, ph, z, d) in enumerate(self.rain):
                if (i % 3 == 0) != front:
                    continue
                v = (t + ph) % 1
                y = -fs * .1 + (H + fs * .2) * v
                xx = x + math.sin(math.tau * (v + ph)) * fs * .07
                if fx == "snow":
                    stamp(im, sprite("flake" if i % 2 else "dot", fs * (.24 if i % 2 else .1) * z, "#ffffff" if i % 4 else "#bfeaff"), xx, y, d * 120 * v)
                else:
                    stamp(im, sprite("rect", fs * .17 * z, pal[i % 5]), xx, y, d * 360 * v + i * 40)
        elif fx == "heart":
            for i, (x, ph, z, d) in enumerate(self.rain[::2]):
                if (i % 3 == 0) != front:
                    continue
                v = (t + ph) % 1
                stamp(im, sprite("heart", fs * .3 * z * min(1, v * 5), "#ff2f6d" if i % 2 else "#ff8cc0"), x + math.sin(math.tau * v) * fs * .06, y1 - (y1 - y0 + fs * .15) * v, d * 14 * math.sin(math.tau * v), min(1, (1 - v) * 4))
        elif fx == "fire" and not front:
            m = max(6, int((x1 - x0) / fs * 5.5))
            for i in range(m):
                v = (t * 2 + (i * .618) % 1) % 1
                x = x0 + (i + .5) / m * (x1 - x0)
                z = fs * (.5 - .3 * v)
                stamp(im, sprite("flame", z, "#f0330f"), x + math.sin(math.tau * (v + i * .3)) * fs * .03, y0 + fs * .2 - v * fs * .36, 8 * math.sin(i + math.tau * v), min(1, (1 - v) * 2.5))
        elif fx == "crown" and front:
            z = fs * .62
            stamp(im, sprite("crown", z), (x0 + x1) / 2, y0 - z * .2 - abs(math.sin(math.tau * t)) * fs * .07, 5 * math.sin(math.tau * t))
        elif fx == "flower" and front:
            spots = [(x0, y0 + fs * .02), (x1, y1 - fs * .1), (x0 + fs * .05, y1), (x1 - fs * .02, y0 + fs * .05)]
            for i, (x, y) in enumerate(spots if x1 - x0 > fs * 1.6 else spots[:2]):
                z = fs * (.36 if i < 2 else .25) * (1 + .1 * math.sin(math.tau * (t + i * .25)))
                stamp(im, sprite("flower", z, "#ff9fd0" if i % 2 else "#ffffff"), x, y, 18 * math.sin(math.tau * (t + i * .3)))


# ================================================================ rasmdan
MOTIONS = [("✨ Yaltirash", "✨"), ("🔄 Aylanish", "💫"), ("🏀 Sakrash", "🎈"), ("💓 Yurak urishi", "💓")]


class Picture:
    def __init__(self, raw, motion, size):
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGBA")
        self.W = self.H = size
        self.m = motion
        q = int(size * .86)
        if im.getchannel("A").getextrema()[0] > 250:          # foni bor rasm: doira qilib kesamiz
            im = ImageOps.fit(im, (q, q), Image.LANCZOS)
            mask = Image.new("L", (q * 4, q * 4))
            ImageDraw.Draw(mask).ellipse((4, 4, q * 4 - 5, q * 4 - 5), fill=255)
            im.putalpha(mask.resize((q, q), Image.LANCZOS))
        else:
            im = im.crop(im.getchannel("A").getbbox())
            im = ImageOps.contain(im, (q, q), Image.LANCZOS)
        self.im = im

    def frame(self, t):
        out, im, S = Image.new("RGBA", (self.W, self.H)), self.im, self.W
        c = S / 2
        if self.m == 0:
            x = (-.4 + 2 * min(1, t / .6)) * im.width
            b = Image.new("L", im.size)
            w, h = im.width * .16, im.height
            ImageDraw.Draw(b).polygon([(x, 0), (x + w, 0), (x + w - h * .5, h), (x - h * .5, h)], fill=190)
            b = ImageChops.multiply(b.filter(ImageFilter.GaussianBlur(S * .02)), im.getchannel("A"))
            lit = Image.new("RGBA", im.size, (255, 255, 255, 0))
            lit.putalpha(b)
            im = im.copy()
            im.alpha_composite(lit)
            stamp(out, im, c, c)
            for px, py, p in ((.2, .22, .45), (.82, .3, .6), (.75, .8, .75)):
                v = (t - p) / .25
                if 0 < v < 1:
                    stamp(out, sprite("star", S * .24 * math.sin(math.pi * v)), px * S, py * S, 50 * v)
        elif self.m == 1:
            k = max(.04, abs(math.cos(math.tau * t)))
            stamp(out, im.resize((max(2, int(im.width * k)), im.height), Image.BICUBIC), c, c)
        elif self.m == 2:
            v = abs(math.sin(math.tau * t))
            k = .84 + .06 * min(1, v * 3)
            im = im.resize((int(im.width * (1.74 - k) * .92), int(im.height * k)), Image.BICUBIC)
            stamp(out, im, c, S - im.height / 2 - 1 - v * S * .2, 5 * math.sin(math.tau * t))
        else:
            v = (t * 2) % 1
            k = .88 + .14 * (math.sin(math.pi * v / .3) if v < .3 else .5 * math.sin(math.pi * (v - .3) / .25) if v < .55 else 0)
            stamp(out, im.resize((int(im.width * k), int(im.height * k)), Image.BICUBIC), c, c)
        return out


# ================================================================ videodan
SHAPES = [("⭕ Doira", "🎬"), ("🏅 Oltin ramka", "⭐"), ("❤️ Yurak", "❤️"), ("🎞 To'liq kadr", "🎬")]


def shape_layers(shape, w, h):
    """Shaffoflik niqobi va ustiga tushadigan ramka."""
    k = 4
    m, top = Image.new("L", (w * k, h * k)), Image.new("RGBA", (w * k, h * k))
    d = ImageDraw.Draw(m)
    W, H = w * k, h * k
    if shape == 2:
        pts = [(16 * math.sin(a) ** 3 / 16.6, -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 14.8) for a in [i * math.pi / 90 for i in range(180)]]
        p = [(W / 2 + x * W / 2, H * .47 + y * H / 2) for x, y in pts]
        d.polygon(p, fill=255)
        ImageDraw.Draw(top).line(p + p[:2], fill=(255, 60, 100, 255), width=max(4, W // 28), joint="curve")
    elif shape == 3:
        d.rounded_rectangle((0, 0, W - 1, H - 1), min(W, H) // 9, fill=255)
    else:
        d.ellipse((2, 2, W - 3, H - 3), fill=255)
        if shape == 1:
            t = ImageDraw.Draw(top)
            for f, c in ((0, (120, 66, 0)), (.008, (255, 214, 82)), (.03, (255, 246, 190)), (.042, (240, 160, 24)), (.062, (120, 66, 0))):
                q = W * f
                t.ellipse((q + 2, q + 2, W - q - 3, H - q - 3), outline=c + (255,), width=max(2, int(W * (.07 - f))))
    return m.resize((w, h), Image.LANCZOS), top.resize((w, h), Image.LANCZOS)


def clip_video(raw, shape, kind, seconds):
    """Videoning 3 soniyasidan stiker yoki emoji yasaydi."""
    emoji = kind == "e"
    S = 100 if emoji else 512
    speed = 1.0
    if seconds and 3 <= seconds <= 5:              # 3-5 soniyalisi to'liq sig'sin
        speed = 2.85 / (seconds + .4)
    with tempfile.TemporaryDirectory() as d:
        src, mid, out = (os.path.join(d, n) for n in ("in", "mid.raw", "out.raw"))
        with open(src, "wb") as f:
            f.write(raw)
        if shape == 3:
            vf = f"scale={S}:{S}:force_original_aspect_ratio=decrease:force_divisible_by=2"
        else:                                         # yuz odatda yuqoriroqda bo'ladi
            vf = f"crop='min(iw,ih)':'min(iw,ih)':(iw-ow)/2:(ih-oh)*0.3,scale={S}:{S}"
        # yakuniy o'lchamni bilish uchun PNG kadr
        one = os.path.join(d, "one.png")
        subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-i", src, "-vf", vf, "-frames:v", "1", one], check=True, capture_output=True, timeout=300)
        w, h = Image.open(one).size
        subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-threads", "1", "-t", "6", "-i", src, "-an", "-vf", f"setpts={speed:.4f}*(PTS-STARTPTS),fps={FPS},{vf},setsar=1",
                        "-t", "2.9", "-f", "rawvideo", "-pix_fmt", "rgb24", mid], check=True, capture_output=True, timeout=600)
        W, H = (S, S) if emoji else (w, h)
        mask, top = shape_layers(shape, w, h)
        n = 0
        with open(mid, "rb") as a, open(out, "wb") as b:
            while len(buf := a.read(w * h * 3)) == w * h * 3:
                im = Image.frombytes("RGB", (w, h), buf).convert("RGBA")
                im.putalpha(mask)
                im.alpha_composite(top)
                if (W, H) != (w, h):
                    big = Image.new("RGBA", (W, H))
                    big.paste(im, ((W - w) // 2, (H - h) // 2))
                    im = big
                b.write(im.tobytes())
                n += 1
        if n < 3:
            raise ValueError("Videoda kadr topilmadi")
        limit = 63_000 if emoji else 250_000
        return [encode(out, W, H, limit, rates=(150, 100, 60) if emoji else (600, 420, 260))]


# ================================================================ video
def ffmpeg_path():
    try:
        import imageio_ffmpeg
    except ImportError:                     # requirements.txt yangilanmagan bo'lsa ham ishlasin
        p = shutil.which("ffmpeg")
        if p:
            return p
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg==0.6.0"], check=True, timeout=300)
        import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def encode(src, w, h, limit, rates=None):
    out = src + ".webm"
    blob = b""
    for crf, rate in [(30, f"{k}k") for k in rates] if rates else [(c, "0") for c in (26, 36, 46, 56, 63)]:
        subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(FPS),
                        "-i", src, "-an", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", str(crf), "-b:v", rate,
                        "-deadline", "good", "-cpu-used", "5", "-threads", "1", "-auto-alt-ref", "0", out],
                       check=True, capture_output=True, timeout=600)
        with open(out, "rb") as f:
            blob = f.read()
        if len(blob) <= limit:
            break
    return blob


def tiles_for(text):
    """Emoji nechta katakka bo'linadi."""
    return 1 if len(text) <= 3 else min(6, max(2, round(len(text) * .5)))


def make_videos(scene, tiles):
    """tiles=0: bitta stiker. Aks holda sahna 100x100 bo'laklarga bo'linadi."""
    with tempfile.TemporaryDirectory() as d:
        n = max(1, tiles)
        paths = [os.path.join(d, f"{i}.raw") for i in range(n)]
        files = [open(p, "wb") for p in paths]
        for i in range(N):
            im = scene.frame(i / N)
            if not tiles:
                files[0].write(im.tobytes())
                continue
            im = im.resize((100 * tiles, 100), Image.LANCZOS)
            for k, f in enumerate(files):
                f.write(im.crop((100 * k, 0, 100 * k + 100, 100)).tobytes())
        for f in files:
            f.close()
        w, h = (100, 100) if tiles else (scene.W, scene.H)
        return [encode(p, w, h, 63_000 if tiles else 250_000) for p in paths]


def lettering_videos(text, style, kind):
    if kind == "e":
        k = tiles_for(text)
        return make_videos(Lettering(text, style, 200 * k, 200, [text]), k)
    return make_videos(Lettering(text, style, 512), 0)


def catalog(text):
    """Foydalanuvchi yozuvi 12 xil uslubda, raqamlangan."""
    cw, ch, cols = 420, 230, 3
    rows = -(-len(STYLES) // cols)
    im = Image.new("RGB", (cols * cw, rows * ch), (24, 34, 58))
    d = ImageDraw.Draw(im)
    for i, s in enumerate(STYLES):
        x, y = i % cols * cw, i // cols * ch
        d.rounded_rectangle((x + 8, y + 8, x + cw - 8, y + ch - 8), 22, fill=(38, 52, 84))
        p = Lettering(text, i, cw - 40, 160).frame(.3)
        im.paste(p, (x + 20, y + 56), p)
        d.rounded_rectangle((x + 18, y + 18, x + 66, y + 54), 12, fill=(255, 205, 60))
        d.text((x + 42, y + 36), str(i + 1), font=font("mont.ttf", 24), fill=(40, 25, 0), anchor="mm")
        d.text((x + 76, y + 36), s["name"], font=font("mont.ttf", 20), fill=(215, 226, 248), anchor="lm")
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return b.getvalue()


# ================================================================ Telegram
KW = dict(read_timeout=120, write_timeout=120, connect_timeout=30, pool_timeout=60)
HELLO = ("Salom! 👋 Men yozuvingizdan harakatlanadigan 💎 Premium emoji va 🎟 stiker yasayman.\n\n"
         "✍️ Ismingiz yoki istalgan so'zni yozing. Masalan: Yanvar\n"
         "🖼 Yoki rasm yuboring, uni harakatga keltiraman.\n"
         "🎬 Yoki 3–5 soniyalik video yuboring, undan stiker yasayman.")


def main():
    from telegram import BotCommand, InlineKeyboardButton as B, InlineKeyboardMarkup as KB, InputSticker, Update
    from telegram.constants import StickerFormat, StickerType
    from telegram.error import BadRequest, RetryAfter
    from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

    lock = asyncio.Lock()

    def style_kb():
        b = [B(f"{i + 1} {s['emo']}", callback_data=f"s:{i}") for i, s in enumerate(STYLES)]
        return KB([b[i:i + 4] for i in range(0, len(b), 4)] + [[B("🎁 Hammasi, 12 xil uslubda", callback_data="s:all")]])

    def kind_kb(back):
        return KB([[B("💎 Premium emoji", callback_data="k:e"), B("🎟 Stiker", callback_data="k:s")], [B("⬅️ Orqaga", callback_data=back)]])

    async def start(update, context):
        context.user_data.clear()
        await context.bot.send_message(update.effective_chat.id, HELLO)

    async def show_styles(context, chat_id, text):
        pic = await asyncio.to_thread(catalog, text)
        await context.bot.send_photo(chat_id, pic, caption=f"«{text}» uchun uslub tanlang 👇", reply_markup=style_kb(), **KW)

    async def on_text(update, context):
        chat_id, text = update.effective_chat.id, clean(update.message.text or "")
        bad = bad_chars(text)
        if bad or not text.strip(" .,-'\""):
            await context.bot.send_message(chat_id, "Faqat harf, raqam va oddiy belgilar bo'lsin (emojisiz) ✍️")
            return
        if len(text) > MAX_LEN:
            await context.bot.send_message(chat_id, f"Biroz uzun ekan. {MAX_LEN} belgigacha yozing ✍️")
            return
        context.user_data.update(text=text, photo=None, clip=None, style=None)
        await context.bot.send_chat_action(chat_id, "upload_photo")
        try:
            await show_styles(context, chat_id, text)
        except Exception:
            log.exception("Katalogda xato")
            await context.bot.send_message(chat_id, "Xatolik bo'ldi 😕 Qayta yozib ko'ring.")

    async def on_photo(update, context):
        m = update.message
        f = m.photo[-1] if m.photo else m.document
        chat_id = update.effective_chat.id
        if (f.file_size or 0) > 10_000_000:
            await context.bot.send_message(chat_id, "Rasm juda katta. 10 MB dan kichigini yuboring.")
            return
        context.user_data.update(photo=f.file_id, text=None, clip=None, style=None)
        kb = KB([[B(MOTIONS[i][0], callback_data=f"m:{i}") for i in p] for p in ((0, 1), (2, 3))])
        await context.bot.send_message(chat_id, "Zo'r rasm! Qanday harakatlansin? 👇", reply_markup=kb)

    async def on_video(update, context):
        m = update.message
        f = m.video or m.video_note or m.animation or m.document
        chat_id = update.effective_chat.id
        if (f.file_size or 0) > 19_000_000:
            await context.bot.send_message(chat_id, "Video juda katta. 20 MB dan kichik, 3–5 soniyalik video yuboring.")
            return
        sec = getattr(f, "duration", None)
        sec = sec.total_seconds() if hasattr(sec, "total_seconds") else sec
        context.user_data.update(clip=f.file_id, clip_sec=sec, photo=None, text=None, style=None)
        kb = KB([[B(SHAPES[i][0], callback_data=f"v:{i}") for i in p] for p in ((0, 1), (2, 3))])
        note = "\nVideo uzunroq ekan, boshidagi 3 soniyasini olaman." if sec and sec > 5 else ""
        await context.bot.send_message(chat_id, "Zo'r video! Qanday shaklda bo'lsin? 👇" + note, reply_markup=kb)

    async def on_pick(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        chat_id = q.message.chat_id
        what, val = q.data.split(":")
        if not ud.get({"s": "text", "m": "photo", "v": "clip"}[what]):
            await context.bot.send_message(chat_id, HELLO)
            return
        ud["style"] = val
        if what == "s":
            name = "12 xil uslub" if val == "all" else f"{STYLES[int(val)]['emo']} {STYLES[int(val)]['name']}"
        else:
            name = (MOTIONS if what == "m" else SHAPES)[int(val)][0]
        await context.bot.send_message(chat_id, f"Tanlandi: {name}\n\nNima yasaymiz?\n💎 Premium emoji: ishlatish uchun Telegram Premium kerak\n🎟 Stiker: hammada ishlaydi",
                                       reply_markup=kind_kb("again"))

    async def on_again(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        if ud.get("text"):
            await context.bot.send_message(q.message.chat_id, f"«{ud['text']}» uchun uslub tanlang 👇", reply_markup=style_kb())
        else:
            await context.bot.send_message(q.message.chat_id, HELLO)

    async def on_new(update, context):
        await update.callback_query.answer()
        await start(update, context)

    async def calm(call):
        """Telegram «sekinroq» desa, kutib qayta uradi."""
        for _ in range(4):
            try:
                return await call()
            except RetryAfter as e:
                await asyncio.sleep(float(e.retry_after) + 1)
        return await call()

    async def put(bot, uid, prefix, title, items, emoji):
        """Shaxsiy to'plamga qo'shadi. To'lgan bo'lsa, keyingisini ochadi. To'plam nomini qaytaradi."""
        extra = dict(sticker_type=StickerType.CUSTOM_EMOJI) if emoji else {}
        room = 200 if emoji else 120
        for n in range(1, 60):
            pack = f"{prefix}{n}_{uid}_by_{bot.username}"
            try:
                have = len((await calm(lambda: bot.get_sticker_set(pack, **KW))).stickers)
            except BadRequest:
                have = 0
            if have + len(items) <= room:
                break
        for it in items:
            if have:
                await calm(lambda: bot.add_sticker_to_set(user_id=uid, name=pack, sticker=it, **KW))
            else:
                await calm(lambda: bot.create_new_sticker_set(user_id=uid, name=pack, title=f"{title} {n}", stickers=[it], **extra, **KW))
            have += 1
        return pack

    async def on_make(update, context):
        q, ud, bot = update.callback_query, context.user_data, context.bot
        chat_id, uid, kind = q.message.chat_id, q.from_user.id, q.data[2]
        text, photo, style = ud.get("text"), ud.get("photo"), ud.get("style")
        clip, sec = ud.get("clip"), ud.get("clip_sec")
        if style is None or not (text or photo or clip):
            await q.answer()
            await bot.send_message(chat_id, HELLO)
            return
        if ud.get("busy"):
            await q.answer("Oldingisi tayyorlanyapti, biroz kuting ⏳", show_alert=True)
            return
        ud["busy"] = True
        await q.answer()
        msg = None
        try:
            msg = await bot.send_message(chat_id, "Navbatga qo'yildi... ⏳" if lock.locked() else "Yasayapman... ⏳ 5–10 daqiqa kuting." if style == "all" else "Yasayapman... ⏳ 2–4 daqiqa kuting." if clip else "Yasayapman... ⏳ 1–2 daqiqa kuting.")
            async with lock:
                jobs = range(len(STYLES)) if style == "all" else [int(style)]
                raw = None
                if photo or clip:
                    raw = bytes(await (await bot.get_file(photo or clip, **KW)).download_as_bytearray(**KW))
                pack = None
                for i, j in enumerate(jobs):
                    if len(jobs) > 1:
                        try:
                            await msg.edit_text(f"Yasayapman... ⏳ {i + 1}/{len(jobs)}: {STYLES[j]['name']}")
                        except Exception:
                            pass
                    if clip:
                        vids, emo = await asyncio.to_thread(clip_video, raw, j, kind, sec), SHAPES[j][1]
                    elif photo:
                        scene = await asyncio.to_thread(Picture, raw, j, 200 if kind == "e" else 512)
                        vids, emo = await asyncio.to_thread(make_videos, scene, 1 if kind == "e" else 0), MOTIONS[j][1]
                    else:
                        vids, emo = await asyncio.to_thread(lettering_videos, text, j, kind), STYLES[j]["emo"]
                    items = [InputSticker(sticker=v, emoji_list=[emo], format=StickerFormat.VIDEO) for v in vids]
                    pack = await put(bot, uid, "emoji" if kind == "e" else "stiker", "Emojilarim" if kind == "e" else "Stikerlarim", items, kind == "e")
            rows = [[B("🎨 Boshqa uslub", callback_data="again")]] if text else []
            rows.append([B("✍️ Yangi yozuv", callback_data="new")])
            if kind == "e":
                parts = tiles_for(text) if text else 1
                note = f"\n\nYozuv {parts} ta bo'lakdan iborat. To'plam oxiridagi {parts} tasini ketma-ket bossangiz, so'z to'liq chiqadi." if parts > 1 and style != "all" else ""
                if parts > 1 and style == "all":
                    note = f"\n\nHar bir uslub {parts} ta bo'lakdan iborat, ketma-ket bossangiz so'z to'liq chiqadi."
                rows.insert(0, [B("💎 Emojilarimni ochish", url=f"https://t.me/addemoji/{pack}")])
                await bot.send_message(chat_id, "Premium emoji tayyor! ✅" + note, reply_markup=KB(rows))
            else:
                if style != "all":
                    st = (await bot.get_sticker_set(pack, **KW)).stickers[-1]
                    await bot.send_sticker(chat_id, st.file_id, **KW)
                rows.insert(0, [B("🎟 Stikerlarimni ochish", url=f"https://t.me/addstickers/{pack}")])
                await bot.send_message(chat_id, "Stiker tayyor! ✅", reply_markup=KB(rows))
        except Exception:
            log.exception("Yasashda xato")
            await bot.send_message(chat_id, "Xatolik bo'ldi 😕 Birozdan keyin qayta urinib ko'ring.")
        finally:
            ud["busy"] = False
            if msg:
                try:
                    await msg.delete()
                except Exception:
                    pass

    async def on_rtz(update, context):
        chat_id, uid, bot = update.effective_chat.id, update.effective_user.id, context.bot
        pack = f"rtz_{uid}_by_{bot.username}"
        items = [("rtz_harflar", "⭐"), ("rtz_oy", "🌙"), ("rtz_yaltirash", "✨"), ("rtz_aylanish", "🏅"), ("rtz_nur", "☀️")]
        try:
            try:
                have = len((await bot.get_sticker_set(pack, **KW)).stickers)
            except BadRequest:
                have = 0
            for name, emo in items[have:]:
                it = InputSticker(sticker=data(name + ".webm"), emoji_list=[emo], format=StickerFormat.VIDEO)
                if have:
                    await calm(lambda: bot.add_sticker_to_set(user_id=uid, name=pack, sticker=it, **KW))
                else:
                    await calm(lambda: bot.create_new_sticker_set(user_id=uid, name=pack, title="RTZ", stickers=[it], sticker_type=StickerType.CUSTOM_EMOJI, **KW))
                have += 1
            await bot.send_message(chat_id, "RTZ emojilari tayyor! ✅", reply_markup=KB([[B("💎 Emojilarni ochish", url=f"https://t.me/addemoji/{pack}")]]))
        except Exception:
            log.exception("RTZ emojida xato")
            await bot.send_message(chat_id, "Xatolik bo'ldi 😕 /rtz ni qayta bosing.")

    async def setup(app):
        try:
            await app.bot.set_my_commands([BotCommand("start", "Yangi yozuv yasash"), BotCommand("rtz", "RTZ emojilari")])
        except Exception:
            log.exception("Buyruqlar ro'yxati o'rnatilmadi")
        asyncio.get_running_loop().run_in_executor(None, ffmpeg_path)

    threading.Thread(target=run_http, daemon=True).start()
    asyncio.set_event_loop(asyncio.new_event_loop())      # yangi Python uchun kerak
    app = Application.builder().token(os.environ["BOT_TOKEN"]).post_init(setup).build()
    app.add_handler(CommandHandler(["start", "help", "new", "yozuv"], start))
    app.add_handler(CommandHandler("rtz", on_rtz, block=False))
    app.add_handler(CallbackQueryHandler(on_pick, pattern=r"^(s:(\d+|all)|m:\d|v:\d)$"))
    app.add_handler(CallbackQueryHandler(on_make, pattern=r"^k:[es]$", block=False))
    app.add_handler(CallbackQueryHandler(on_again, pattern=r"^again$"))
    app.add_handler(CallbackQueryHandler(on_new, pattern=r"^new$"))
    app.add_handler(MessageHandler(filters.VIDEO | filters.VIDEO_NOTE | filters.ANIMATION | filters.Document.VIDEO, on_video))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text, block=False))
    log.info("Bot ishga tushdi")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


class Ping(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


def run_http():
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), Ping).serve_forever()


if __name__ == "__main__":
    main()
