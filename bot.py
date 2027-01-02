"""Animatsiyali yozuvlardan Premium emoji va stiker yasaydigan Telegram bot."""
import asyncio
import colorsys
import gzip
import io
import json
import logging
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, HTTPServer

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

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
    dict(name="Klip", emo="🎬", font="fira.ttf", fill=("v", "#ffffff", "#ffffff", "#eeeeee"), ol=(.13, "#000000"), ex="#000000", fx="none", move="fly", edge="#ffffff"),
    dict(name="Oltin klip", emo="🏆", font="fira.ttf", fill=("v", "#fff3b0", "#ffcb38", "#f09a00"), ol=(.13, "#241000"), ex="#241000", fx="none", move="fly", edge="#ffd75e"),
    dict(name="O'zbekiston", emo="🇺🇿", font="fira.ttf", fill=("v",) + ("#12a5d8",) * 6 + ("#e8112d",) + ("#ffffff",) * 6 + ("#e8112d",) + ("#22b14c",) * 6, ol=(.13, "#06182e"), ex="#06182e", fx="none", move="fly", edge="#ffffff"),
    # vec: vektor (.TGS), har qanday kattalikda tiniq: yuz, yorug' qirra, soya qirra, yon devor, chegara, chet
    dict(name="3D tilla", emo="🥇", font="mont.ttf", fill=("v", "#fff6c8", "#ffd24d", "#dc8f1c", "#ffdc74"), ol=(.08, "#07123e"), ex="#6a3803", fx="spark",
         vec=(("#fff6c8", "#ffd24d", "#dc8f1c", "#ffdc74"), "#fff4c4", "#a8620c", ("#b46c14", "#4a2500"), "#07123e", "#ffe9a8")),
    dict(name="3D kumush", emo="🥈", font="mont.ttf", fill=("v", "#ffffff", "#dbe6f4", "#8ea2c0", "#eef5ff"), ol=(.08, "#0b1a3a"), ex="#3b4a66", fx="spark",
         vec=(("#ffffff", "#dbe6f4", "#8ea2c0", "#eef5ff"), "#ffffff", "#66799a", ("#7d8fae", "#2a3650"), "#0b1a3a", "#e6f0ff")),
    dict(name="3D yoqut", emo="❤️", font="mont.ttf", fill=("v", "#ffc2cc", "#ff4d6a", "#c30f35", "#ff7288"), ol=(.08, "#2b0412"), ex="#5e0418", fx="spark",
         vec=(("#ffc2cc", "#ff4d6a", "#c30f35", "#ff7288"), "#ffe3e8", "#8c0a28", ("#a30f30", "#3f0212"), "#2b0412", "#ffd9a0")),
    dict(name="Bantik", emo="🎀", font="anton.ttf", fill=("glitter", "#ff62ad", "#d8145f", "#a50b49"), ol=(.07, "#f5bd45"), ex="#8a4b08", fx="bow", edge="#fff2bd"),
]
def guess_decor(emoji, code):
    """Stikerning emojisi va rangiga qarab bezak tanlaydi."""
    for k, chars in enumerate(("", "❄☃⛄🌨🧊🎄🎅", "❤💖💕💗💘💝💓💞😍🥰😘💋", "🌸🌹🌺🌷💐🌼🌻", "🔥", "👑🤴👸", "🎉🎊🥳🎂🎈")):
        if emoji and emoji[0] in chars:
            return str(k)
    h, q, v = colorsys.rgb_to_hsv(*(x / 255 for x in rgb("#" + code[9:15])))
    return "1" if .47 < h < .6 and q > .25 and v > .75 else "0"


LATIN_ONLY = {"script.otf", "comic.ttf", "anton.ttf"}


FONTS = ["fira.ttf", "mont.ttf", "bitter.ttf", "comic.ttf", "anton.ttf", "script.otf", "pacifico.ttf", "lobster.ttf"]
JOINED = {"pacifico.ttf", "lobster.ttf"}                    # harflari ulangan shriftlar
DECOR = [("spark", "✨"), ("frost", "❄️"), ("heart", "💖"), ("flower", "🌸"), ("fire", "🔥"), ("crown", "👑"), ("confetti", "🎉"), ("none", "🚫"), ("bow", "🎀")]
# uslub yaratish: (tugma, turi, uch rang)
FILLS = [("🥇 Oltin", "v", "fff3b0", "ffcb38", "e08a00"), ("🥈 Kumush", "v", "ffffff", "cfdbea", "8ea2c0"), ("❤️ Qizil", "v", "ff9aa8", "f0213f", "b00828"),
         ("🩷 Pushti", "v", "ffd6ee", "ff6fbf", "e0268c"), ("🩵 Havorang", "v", "dcfaff", "6fdcff", "1f9fe8"), ("💙 Ko'k", "v", "a8ccff", "2f74f5", "0f3fb8"),
         ("💚 Yashil", "v", "d8ffa8", "4fd24a", "138a3c"), ("💜 Binafsha", "v", "e4c8ff", "9a50f5", "5f18c0"), ("🧡 To'q sariq", "v", "ffd9a0", "ff8a1f", "e04a00"),
         ("🤍 Oq", "v", "ffffff", "ffffff", "e6ebf4"), ("🖤 Qora", "v", "5a6070", "23262f", "0a0b10"), ("🌈 Kamalak", "r", "ff4d5e", "ffd60a", "2fb5ff"),
         ("✨ Pushti yaltiroq", "g", "ff62ad", "d8145f", "a50b49"), ("✨ Oltin yaltiroq", "g", "ffe07a", "e6a41c", "b87408"), ("✨ Ko'k yaltiroq", "g", "6fb4ff", "1c5fe0", "0c3a9c")]
LINES = [("⚪ Oq", "ffffff", 4), ("⚫ Qora", "0a0c14", 4), ("🟡 Oltin", "f0b23a", 4), ("🔵 To'q ko'k", "0b1f5c", 4), ("🔴 Qizil", "8a0a22", 4), ("🟣 Binafsha", "3a0f7a", 4),
         ("🟢 Yashil", "0b5128", 4), ("🚫 Chegarasiz", "1b2030", 0)]
B36 = "0123456789abcdefghijklmnopqrstuvwxyz"
KEYS = 8                                                    # harakat nuqtalari
MOVES = {"m": "🎯 Namunaniki", "f": "🚀 Uchib kelish", "w": "🌊 To'lqin", "j": "🏀 Sakrash", "n": "✨ Yaltirash"}


def path_of(code):
    """Kod -> (yuqoriga siljish, kattalik, burilish) nuqtalari."""
    if len(code) != KEYS * 3:
        return [(0, 1, 0)] * KEYS
    q = [B36.index(c) - 18 for c in code]
    return [(q[i] / 17 * .5, 1 + q[i + 1] / 17 * .5, q[i + 2] / 17 * 45) for i in range(0, len(q), 3)]


def path_at(path, t):
    """Nuqtalar orasida silliq harakat."""
    x = (t % 1) * len(path)
    i, k = int(x), x % 1
    p = [path[(i + d) % len(path)] for d in (-1, 0, 1, 2)]
    return tuple(.5 * (2 * b + (c - a) * k + (2 * a - 5 * b + 4 * c - d) * k * k + (3 * b - a - 3 * c + d) * k ** 3) for a, b, c, d in zip(*p))


def style_of(style):
    """Raqam: tayyor uslub. Matn: namunadan olingan uslub kodi."""
    if isinstance(style, dict):
        return style
    style = str(style).removeprefix("S:")                    # S: rasmga qo'llangan tayyor uslub
    if not str(style).isdigit():
        c = str(style)
        col = ["#" + c[3 + i * 6:9 + i * 6] for i in range(5)]
        move, width, edge = c[0], int(c[33]), c[34] == "1"
        s = dict(name="Mening uslubim", emo="🎨", font=FONTS[int(c[1])], fill=("rainbow",) if c[2] == "r" else ("glitter" if c[2] == "g" else "v", *col[:3]),
                 ex=col[3] if sum(rgb(col[3])) < 380 else "#%02x%02x%02x" % tuple(v * 45 // 100 for v in rgb(col[3])), fx=DECOR[int(c[35:36] or (7 if move == "f" else 0)) % len(DECOR)][0], move={"f": "fly", "w": "wave", "j": "jump", "n": "none", "m": "path"}[move], path=path_of(c[36:]))
        if width or move == "f":
            s["ol"] = (max(6 if move == "f" else 3, width) / 60, col[3])
        if edge or move == "f":
            s["edge"] = col[4] if edge else col[3]
        return s
    return STYLES[int(style)]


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
    elif kind == "ice":
        for col2, w in (((18, 160, 235, 255), .15), ((200, 244, 255, 255), .075)):
            w = max(2, int(q * w * .8))
            for k in range(6):
                a = k * math.pi / 3
                x, y = math.sin(a), -math.cos(a)
                d.line((c, c, c + x * r * .84, c + y * r * .84), fill=col2, width=w)
                for b, m in ((.42, .3), (.66, .22)):
                    for sg in (-1, 1):
                        d.line((c + x * r * b, c + y * r * b, c + x * r * b + math.sin(a + sg * .8) * r * m, c + y * r * b - math.cos(a + sg * .8) * r * m), fill=col2, width=w)
        d.ellipse((c - r * .15, c - r * .15, c + r * .15, c + r * .15), fill=(255, 255, 255, 255))
    elif kind == "streak":
        d.rounded_rectangle((q * .04, q * .45, q * .96, q * .55), q * .05, fill=col)
    elif kind == "gust":
        d.ellipse((q * .3, q * .08, q * .72, q * .9), fill=col)
        g = im.getchannel("A").filter(ImageFilter.GaussianBlur(q * .03))
        im = Image.new("RGBA", (q, q), col[:3] + (0,))
        im.putalpha(g)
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
    elif kind == "bow":
        P = lambda pts: [(c + x * r, c + y * r) for x, y in pts]
        for k, (a, b, g) in enumerate(((96, 48, 0), (246, 184, 62), (255, 232, 160))):
            z = (1, .84, .4)[k]
            f = (a, b, g, 255)
            for sg in (-1, 1):
                if k < 2:                                    # dumlari
                    d.polygon(P([(sg * .02, .0), (sg * .3 * z, .12), (sg * .62 * z, .88 * z), (sg * .36, .72 * z), (sg * .14 / z, .92 * z)]), fill=f)
                loop = [(sg * (.5 + .46 * z * math.cos(q)), -.3 + .4 * z * math.sin(q) * (1 + .35 * math.cos(q))) for q in [i * math.tau / 40 for i in range(40)]]
                d.polygon(P(loop), fill=f)
            if k < 2:
                d.ellipse((c - r * .2 * z, c - r * .4 * z - r * .08, c + r * .2 * z, c + r * .24 * z - r * .08), fill=f)
        for sg in (-1, 1):                                   # halqa ichi va buklamlar
            d.polygon(P([(sg * .22, -.24), (sg * .74, -.46), (sg * .8, -.3), (sg * .74, -.14)]), fill=(178, 104, 18, 255))
            d.line(P([(sg * .16, -.2), (sg * .5, -.26)]), fill=(120, 64, 4, 255), width=max(1, q // 50) if isinstance(q, int) else 2)
        d.ellipse((c - r * .1, c - r * .3, c + r * .06, c - r * .12), fill=(255, 246, 205, 255))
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
        s = self.s = style_of(style)
        self.fly = s.get("move") == "fly"
        self.n = 84 if self.fly else N                     # kadrlar soni
        if self.fly and s["font"] != "script.otf" and s["font"] not in JOINED:
            text = text.upper()
            lines = [l.upper() for l in lines] if lines else None
        self.lines = lines or split_lines(text)
        self.fname = "fira.ttf" if s["font"] in LATIN_ONLY and any(ord(c) > 126 for c in text) else s["font"]
        self.joined = self.fname in JOINED
        self.script = self.fname == "script.otf" or self.joined
        self.base = .028 if self.script else .012          # harfni sal qalinlashtirish
        self.olw = s.get("ol", (0, None))[0]
        fx = s["fx"]
        if (self.script or self.fname == "comic.ttf") and self.olw > .1:
            self.olw = .1
        self.pad = dict(l=.1, r=.15, t=.18, b=.17)          # shrift o'lchamiga nisbatan
        if fx in ("fire", "crown", "bow"):
            self.pad["t"] = .34 if fx == "fire" else .5
        if fx in ("snow", "frost", "heart", "flower", "confetti"):
            self.pad.update(l=.17, r=.2, t=.24, b=.2)
        if s.get("move") == "none":
            self.pad.update(t=.16, b=.16)
        if self.fly:                                       # harflar uchib kelishi uchun joy
            self.pad = dict(l=.25, r=.25, t=.36, b=.3) if height else dict(l=.27, r=.27, t=.72, b=.42)
        if s.get("move") == "path":                        # siljish va kattalashishga joy
            ups = [p[0] for p in s["path"]]
            big = max(1, max(p[1] for p in s["path"])) - 1
            self.pad["t"] += min(.3, max(0, max(ups))) + big * .6
            self.pad["b"] += min(.3, max(0, -min(ups))) + big * .6
            if max(abs(p[2]) for p in s["path"]) > 3:
                self.pad["t"] += .28
                self.pad["b"] += .28
            self.pad["l"] += big
            self.pad["r"] += big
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
        gap = 0 if self.joined else fs * (.01 if self.script else self.olw * .7 + .012)
        lh = fs * (1.25 if self.joined else .9 if self.script else 1.08)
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
        elif kind == "glitter":
            base = self._vgrad(self.s["fill"][1:], y0, y1)
            dark = base.point(lambda v: v * 52 // 100)
            lite = Image.blend(base, Image.new("RGB", (W, H), (255, 255, 255)), .72)
            g = max(1.6, fs * .024)
            self.fills = []
            for _ in range(4):
                small = Image.effect_noise((int(W / g) + 1, int(H / g) + 1), 70)
                grain = small.resize((W, H), Image.BILINEAR)
                im = Image.composite(base, dark, grain.point(lambda v: max(0, min(255, (v - 70) * 3))))
                im.paste(lite, (0, 0), grain.point(lambda v: max(0, min(255, (v - 168) * 5))))
                self.fills.append(im)
            self.fill = self.fills[0]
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
        tops = [(x + f.getbbox()[0] / 2 + f.getbbox()[2] / 2, y + f.getbbox()[1], i) for i, (f, _, _, x, y, _) in enumerate(self.parts) if y < y0 + fs * .75]
        self.bows = tops[min(1, len(tops) - 1)::3]           # har uchinchi harf ustida bantik
        m = max(9, int(W / max(20, fs) * 3.2))
        self.rain = [((i + r.uniform(.15, .85)) / m * W, r.random(), r.uniform(.6, 1), r.choice((-1, 1))) for i in range(m)]

    def _merge(self, dst, m, x, y):
        b = (x, y, x + m.width, y + m.height)
        dst.paste(ImageChops.lighter(dst.crop(b), m), (x, y))

    def _fly(self, t):
        """Harflar pastdan o'rtadan boshlab uchib chiqadi va joyiga tushadi."""
        W, H, fs, s = self.W, self.H, self.fs, self.s
        sec = t * self.n / FPS                             # 0-1.0 turadi, 1.0-1.15 yo'qoladi, keyin yig'iladi
        if not hasattr(self, "big"):
            k = max(1, round(fs * .04))
            self.big = [ImageOps.expand(ImageChops.lighter(o, e), k + 1).filter(ImageFilter.MaxFilter(2 * k + 1)) for _, o, e, _, _, _ in self.parts]
            self.grow = k + 1
        mid = (self.box[0] + self.box[2]) / 2
        far = sorted({round(abs(x + f.width / 2 - mid)) for f, _, _, x, _, _ in self.parts})
        face, outer, edge = (Image.new("L", (W, H)) for _ in range(3))
        for (f, o, e, x, y, _), big in zip(self.parts, self.big):
            rank = far.index(round(abs(x + f.width / 2 - mid))) / max(1, len(far) - 1)
            up = rot = 0.0
            k = op = 1.0
            if 1.0 <= sec < 1.16:
                op = 1 - (sec - 1.0) / .16
                k = 1 - .25 * (1 - op)
            elif sec >= 1.16:
                p = (sec - 1.18 - rank * min(.55, .09 * len(far))) / .8
                if p <= 0:
                    continue
                if p < .34:
                    q = 1 - (1 - p / .34) ** 2
                    low, high = -fs * 1.05, self.pad["t"] * fs * .72
                    up, op, k = low + (high - low) * q, min(1, p / .22), 1.2
                    rot = 7
                elif p < 1:
                    q = (p - .34) / .66
                    w = 1 - q * q * (3 - 2 * q)
                    up, k, rot = self.pad["t"] * fs * .72 * w - fs * .07 * math.sin(math.pi * q) * q, 1 + .2 * w, 7 * w
            for dst, m, g in ((edge, big, self.grow), (outer, ImageChops.lighter(o, e), 0), (face, f, 0)):
                cx, cy = x + f.width / 2, y + f.height / 2 - up
                if k != 1 or rot:
                    m = m.resize((max(1, round(m.width * k)), max(1, round(m.height * k))), Image.BICUBIC)
                    if rot:
                        m = m.rotate(rot if x + f.width / 2 < mid else -rot, Image.BICUBIC, expand=True)
                if op < 1:
                    m = m.point(lambda v: int(v * op))
                self._merge(dst, m, round(cx - m.width / 2), round(cy - m.height / 2))
        ec = rgb(s["edge"])
        im = Image.new("RGBA", (W, H), ec + (0,))
        glow = edge.filter(ImageFilter.GaussianBlur(max(1.5, fs * .075)))
        im.putalpha(ImageChops.lighter(edge, glow.point(lambda v: int(v * .8))))
        for mask, c in ((outer, rgb(s["ol"][1])),):
            layer = Image.new("RGBA", (W, H), c + (0,))
            layer.putalpha(mask)
            im.alpha_composite(layer)
        b = max(1, round(fs * .03))
        low = ImageChops.subtract(face, ImageChops.offset(face, 0, -b)).filter(ImageFilter.GaussianBlur(b * .5)).point(lambda v: v * 4 // 10)
        x = int(W * 1.5 - (-.25 + 1.8 * min(1, max(0, (sec - .1) / .8))) * W)
        base = self.fill.crop((0, 0, W, H)) if self.fill.size != (W, H) else self.fill
        col = Image.composite(Image.new("RGB", (W, H), (70, 70, 80)), base, low)
        if s["name"] != "Klip" and "band" in self.__dict__ and .1 < sec < .9:
            col = Image.composite(self.white, col, self.band.crop((x, 0, x + W, H)))
        im.alpha_composite(Image.merge("RGBA", (*col.split(), face)))
        if sec < 1.0 or sec > 2.05 or s["fx"] in ("frost", "heart", "confetti"):
            self._fx(im, t, front=True)
        return im

    def frame(self, t):
        if self.fly:
            return self._fly(t)
        if self.s.get("move") == "path":
            up, k, rot = path_at(self.s["path"], t)
            im = self._still(t)
            m = im if abs(k - 1) < .004 else im.resize((max(1, round(self.W * k)), max(1, round(self.H * k))), Image.BICUBIC)
            out = Image.new("RGBA", (self.W, self.H))
            lim = math.degrees(math.atan2(self.H * .35, self.W))   # uzun so'z chetga chiqib ketmasin
            stamp(out, m, self.W / 2, self.H / 2 - max(-.3, min(.3, up)) * self.fs, max(-lim, min(lim, rot)))
            return out
        return self._still(t)

    def _still(self, t):
        W, H, fs, s = self.W, self.H, self.fs, self.s
        face, outer, back = (Image.new("L", (W, H)) for _ in range(3))
        ups = []
        move = s.get("move", "wave")
        for f, o, e, x, y, order in self.parts:
            up = 0
            if move == "wave" and self.joined:               # ulangan harflar uzilmasin
                up = round(fs * .07 * math.sin(math.tau * (t - (x - self.box[0]) / max(1, self.box[2] - self.box[0]) * .6)))
            elif move == "wave":
                d = t * 1.25 - order / self.last * .6
                up = round(fs * .09 * math.sin(math.pi * d / .3)) if 0 < d < .3 else 0
            elif move == "jump":
                up = round(fs * .06 * (1 + math.sin(math.tau * (2 * t - order * .23))))
            ups.append(up)
            self._merge(back, e, x, y - up)
            self._merge(outer, o, x, y - up)
            self._merge(face, f, x, y - up)
        self.ups = ups
        im = Image.new("RGBA", (W, H))
        self._fx(im, t, front=False)
        if s.get("edge"):
            ring = ImageChops.lighter(back, outer).filter(ImageFilter.MaxFilter(2 * max(1, round(fs * .035)) + 1))
            layer = Image.new("RGBA", (W, H), rgb(s["edge"]) + (0,))
            layer.putalpha(ring)
            im.alpha_composite(layer)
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
        elif kind == "glitter":
            col = self.fills[int(t * N + .5) // 5 % 4]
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
        if front and fx in ("spark", "crown", "bow", "snow", "frost", "neon", "heart"):
            pts = self.pts if fx == "spark" else self.pts[:len(self.pts) // 2]
            if fx != "neon":
                for x, y, ph, z in pts:
                    v = (t + ph) % 1
                    if v < .4:
                        stamp(im, sprite("star", fs * .34 * z * math.sin(math.pi * v / .4)), x, y, 60 * v)
        if fx == "frost" and front:                          # yozuvga qo'ngan qor parchalari, shamol va uchqunlar
            for i, (x, y, ph, z) in enumerate(self.pts):
                v = (t + ph) % 1
                k = min(1, v * 5, (1 - v) * 5)
                stamp(im, sprite("ice", fs * (.44 if i % 3 else .3) * z * (.4 + .6 * k)), x + fs * .25 * (v - .5), y + fs * .3 * (v - .5), (1 if i % 2 else -1) * 110 * v, k)
            for i, (x, ph, z, d) in enumerate(self.rain):
                v = (t * 2 + ph) % 1
                y = y0 + (y1 - y0) * ((i * .381) % 1)
                stamp(im, sprite("streak", fs * .34 * z), x + fs * 1.1 * (v - .5), y - fs * .22 * (v - .5), 12, .8 * math.sin(math.pi * v))
            for i, (x, ph, z, d) in enumerate(self.rain[::4]):
                v = (t + ph) % 1
                stamp(im, sprite("gust", fs * .95), x + fs * .8 * (v - .5), (y0 + y1) / 2, 40 * v, .42 * math.sin(math.pi * v))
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
        elif fx == "bow" and front:
            ups = getattr(self, "ups", None)
            for i, (x, y, k) in enumerate(getattr(self, "bows", [((x0 + x1) / 2, y0, None)])):
                z = fs * .56
                stamp(im, sprite("bow", z), x, y - z * .22 - (ups[k] if ups and k is not None else 0), 5 * math.sin(math.tau * (t + i * .3)))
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


class StyledPicture:
    """Rasmni tanlangan uslubda yasaydi: ramkasi, bezagi va harakati bilan."""

    def __init__(self, raw, style, size):
        self.s = s = style_of(style)
        self.W = self.H = size
        self.n = 84 if s.get("move") == "fly" else N
        q = int(size * .7)
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGBA")
        lay = Lettering.__new__(Lettering)
        lay.s, lay.W, lay.H, lay.fs = s, size, size, size * .34
        fill = s["fill"][1:4] if s["fill"][0] in ("v", "glitter") else ("#ff4d8d", "#ffd60a", "#2fb5ff")
        if im.getchannel("A").getextrema()[0] > 250:
            im = ImageOps.fit(im, (q, q), Image.LANCZOS, centering=(.5, .35))
            m = Image.new("L", (q * 4, q * 4))
            ImageDraw.Draw(m).ellipse((4, 4, q * 4 - 5, q * 4 - 5), fill=255)
            im.putalpha(m.resize((q, q), Image.LANCZOS))
        else:
            im = ImageOps.contain(im.crop(im.getchannel("A").getbbox()), (q, q), Image.LANCZOS)
        a = Image.new("L", (size, size))
        a.paste(im.getchannel("A"), ((size - im.width) // 2, (size - im.height) // 2))
        out = Image.new("RGBA", (size, size))
        ex, edge = s["ex"], s.get("edge")
        rings = ([(.075, edge)] if edge else []) + [(.062, ex), (.045, None)]
        for k, c in rings:
            g = a.filter(ImageFilter.GaussianBlur(size * k / 1.6)).point(lambda v: 255 if v > 14 else 0).filter(ImageFilter.GaussianBlur(max(.6, size * .004)))
            base = lay._vgrad(fill, size * .1, size * .9) if c is None else Image.new("RGB", (size, size), rgb(c))
            out.alpha_composite(Image.merge("RGBA", (*base.split(), g)))
        out.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
        self.pic, self.lay = out, lay
        e = size * .13
        lay.box = (int(e), int(e), int(size - e), int(size - e))
        r = random.Random(5)
        lay.pts = [(size / 2 + size * .4 * math.sin(i * math.tau / 7 + .4), size / 2 - size * .4 * math.cos(i * math.tau / 7 + .4), r.random(), r.uniform(.7, 1)) for i in range(7)]
        lay.rain = [((i + r.random()) / 8 * size, r.random(), r.uniform(.6, 1), r.choice((-1, 1))) for i in range(8)]

    def frame(self, t):
        S, mv = self.W, self.s.get("move", "wave")
        out = Image.new("RGBA", (S, S))
        im, x, y, rot, k, op = self.pic, S / 2, S / 2, 0.0, 1.0, 1.0
        if mv == "fly":
            sec = t * self.n / FPS
            if 1 <= sec < 1.16:
                op = 1 - (sec - 1) / .16
            elif sec >= 1.16:
                p = min(1, (sec - 1.16) / 1.1)
                op = min(1, p * 5)
                y += S * .75 * math.exp(-6 * p) * math.cos(9 * p)
                k = 1 + .12 * math.sin(math.pi * min(1, p * 1.5))
                rot = 14 * math.exp(-4 * p) * math.sin(12 * p)
        elif mv == "path":
            up, k, rot = path_at(self.s["path"], t)
            y, k = y - max(-.3, min(.3, up)) * S * .4, min(1.12, k)
        elif mv == "wave":
            y, rot = y - S * .025 * math.sin(math.tau * t), 7 * math.sin(math.tau * t)
        elif mv == "jump":
            v = abs(math.sin(math.tau * t))
            y, k = y - S * .07 * v + S * .03, .96 + .04 * v
        if self.s["fx"] == "fire":
            self.lay._fx(out, t, front=False)
        im = im if k == 1 else im.resize((int(S * k), int(S * k)), Image.BICUBIC)
        stamp(out, im, x, y, rot, op)
        if op > .9:
            self.lay._fx(out, t, front=False) if self.s["fx"] != "fire" else None
            self.lay._fx(out, t, front=True)
        return out


# ================================================================ usta bergan shablon (.TGS / Lottie JSON)
# Shablonda so'z turadigan qatlam nomi ISM bo'ladi (soyasi bo'lsa: ISM 2, ISM 3 ...).
# Bot faqat shu qatlamdagi harflarni almashtiradi, qolgan hamma narsa va harakat o'zidek qoladi.
class TemplateError(Exception):
    pass


def fonttools():
    try:
        import fontTools.ttLib
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "fonttools"], check=True, timeout=300)
        import importlib
        importlib.invalidate_caches()
        import fontTools.ttLib
    return fontTools.ttLib


def text_paths(text, fname):
    """So'zning konturlari: [(v, i, o), ...] va chegarasi."""
    from io import BytesIO
    f = fonttools().TTFont(BytesIO(data(fname)))
    from fontTools.pens.basePen import decomposeQuadraticSegment
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    gs, cm, k = f.getGlyphSet(), f.getBestCmap(), 100 / f["head"].unitsPerEm
    out, x0 = [], 0
    for ch in text:
        g = cm.get(ord(ch))
        if not g:
            continue
        pen = DecomposingRecordingPen(gs)
        gs[g].draw(pen)
        pt = lambda p: ((p[0] + x0) * k, -p[1] * k)
        cur = None
        for op, a in pen.value:
            if op == "moveTo":
                cur = [[pt(a[0])], [(0, 0)], [(0, 0)]]
            elif op == "lineTo":
                cur[0].append(pt(a[0])); cur[1].append((0, 0)); cur[2].append((0, 0))
            elif op in ("curveTo", "qCurveTo"):
                segs = []
                if op == "curveTo":
                    segs = [[pt(p) for p in a]]
                else:
                    if a[-1] is None:                        # boshlang'ich nuqtasiz kontur
                        off = [p for p in a if p]
                        st = ((off[-1][0] + off[0][0]) / 2, (off[-1][1] + off[0][1]) / 2)
                        cur, a = [[pt(st)], [(0, 0)], [(0, 0)]], [*off, st]
                    last = cur[0][-1]
                    for c, e in decomposeQuadraticSegment(a):
                        c, e = pt(c), pt(e)
                        segs.append([tuple(l + (q - l) * 2 / 3 for l, q in zip(last, c)), tuple(l + (q - l) * 2 / 3 for l, q in zip(e, c)), e])
                        last = e
                for c1, c2, e in segs:
                    l = cur[0][-1]
                    cur[2][-1] = (c1[0] - l[0], c1[1] - l[1])
                    cur[0].append(e); cur[1].append((c2[0] - e[0], c2[1] - e[1])); cur[2].append((0, 0))
            elif cur:
                if len(cur[0]) > 1 and math.dist(cur[0][0], cur[0][-1]) < .01:      # yopilish nuqtasi takrorlanmasin
                    cur[1][0] = cur[1][-1]
                    for q in cur:
                        q.pop()
                out.append(cur)
                cur = None
        x0 += gs[g].width
    pts = [p for c in out for p in c[0]]
    if not pts:
        raise TemplateError("Bu yozuvni chiza olmadim")
    return out, (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def template_load(raw):
    try:
        d = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        layers = list(d["layers"]) + [l for a in d.get("assets", []) for l in a.get("layers", [])]
    except Exception:
        raise TemplateError("Bu fayl .TGS yoki Lottie JSON shabloni emas.")
    slots = [l for l in layers if l.get("ty") == 4 and re.match(r"(ism|name|text)\b", str(l.get("nm", "")).strip().lower())]
    if not slots:
        raise TemplateError("Shablonda ISM nomli qatlam yo'q. Ustadan so'rang: so'z turgan qatlam nomini ISM qilib qo'ysin "
                            "(harflar shape/kontur holatida bo'lsin).")
    return d, slots


PAINTS = ("fl", "gf", "st", "gs")


def template_fill(raw, text, fname):
    """Shablondagi so'z o'rniga yangi ismni qo'yadi. Tayyor .TGS baytlarini qaytaradi."""
    d, slots = template_load(raw)
    if fname in LATIN_ONLY and any(ord(c) > 126 for c in text):
        fname = "fira.ttf"
    paths, (x0, y0, x1, y1) = text_paths(text, fname)

    def val(p, dflt):
        if not p:
            return dflt
        k = p.get("k", dflt)
        return k[0].get("s", dflt) if p.get("a") and isinstance(k, list) and k and isinstance(k[0], dict) else k

    def leaves(items, m, found):
        tr = next((i for i in items if i.get("ty") == "tr"), None)
        if tr:
            p, a, sc = val(tr.get("p"), [0, 0]), val(tr.get("a"), [0, 0]), val(tr.get("s"), [100, 100])
            kx, ky = sc[0] / 100, sc[1] / 100
            m = (m[0] * kx, m[1] * ky, m[2] + m[0] * (p[0] - a[0] * kx), m[3] + m[1] * (p[1] - a[1] * ky))
        if any(i.get("ty") in PAINTS for i in items):
            found.append((items, m))
        else:
            for i in items:
                if i.get("ty") == "gr":
                    leaves(i["it"], m, found)

    def shapes(items, m):
        for i in items:
            if i.get("ty") == "sh":
                k = val(i["ks"], None)
                k = k[0] if isinstance(k, list) else k
                for x, y in k["v"]:
                    yield m[2] + m[0] * x, m[3] + m[1] * y
            elif i.get("ty") == "gr":
                sub = []
                leaves([q for q in i["it"] if q.get("ty") == "tr"] + [{"ty": "fl"}], m, sub)
                yield from shapes(i["it"], sub[0][1])

    for l in slots:
        found = []
        leaves(l["shapes"], (1, 1, 0, 0), found)
        pts = [p for items, m in found for p in shapes(items, m)]
        if not pts:
            raise TemplateError("ISM qatlamida harf konturlari topilmadi.")
        bx0, by0, bx1, by1 = min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)
        k = min((bx1 - bx0) / (x1 - x0), (by1 - by0) * 1.15 / (y1 - y0))
        dx, dy = (bx0 + bx1) / 2 - k * (x0 + x1) / 2, (by0 + by1) / 2 - k * (y0 + y1) / 2
        rd = lambda v: round(v, 1)
        new = [{"ty": "sh", "ks": {"a": 0, "k": {"c": True, "v": [[rd(x * k + dx), rd(y * k + dy)] for x, y in v],
                                              "i": [[rd(x * k), rd(y * k)] for x, y in i], "o": [[rd(x * k), rd(y * k)] for x, y in o]}}} for v, i, o in paths]
        groups, seen = [], set()
        for items, m in found:
            paints = []
            for p in items:
                if p.get("ty") not in PAINTS:
                    continue
                p = json.loads(json.dumps(p))
                for q in ("s", "e"):                             # gradient nuqtalari
                    if p["ty"] in ("gf", "gs") and q in p and not p[q].get("a"):
                        p[q]["k"] = [m[2] + m[0] * p[q]["k"][0], m[3] + m[1] * p[q]["k"][1]]
                if "w" in p and not p["w"].get("a"):
                    p["w"]["k"] = p["w"]["k"] * abs(m[0])
                paints.append(p)
            key = json.dumps([{a: b for a, b in p.items() if a not in ("s", "e", "nm", "ix", "mn", "cix", "hd")} for p in paints])
            if key in seen:                                      # har harfga alohida berilgan bir xil bo'yoq
                continue
            seen.add(key)
            if fname in JOINED:
                paints.sort(key=lambda p: p["ty"] in ("st", "gs"))
            groups.append({"ty": "gr", "it": new + paints + [{"ty": "tr", "p": {"a": 0, "k": [0, 0]}, "a": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [100, 100]},
                                                              "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100}}]})
        l["shapes"] = groups
    d["tgs"] = 1
    if d.get("w") != 512 or d.get("h") != 512 or d.get("fr", 60) not in (30, 60) or (d["op"] - d["ip"]) / d["fr"] > 3.01:
        raise TemplateError("Shablon 512x512, 30 yoki 60 kadr va 3 soniyadan oshmagan bo'lishi kerak.")
    out = gzip.compress(json.dumps(d, separators=(",", ":"), ensure_ascii=False).encode(), 9)
    if len(out) > 64 * 1024:
        raise TemplateError("Natija 64 KB dan oshib ketdi. Qisqaroq ism yoki soddaroq shrift tanlang.")
    return out


# ================================================================ vektorli 3D yozuv
OP = 176                                                     # 60 kadr/s da 2.93 soniya
_ease = {"i": {"x": .4, "y": 1}, "o": {"x": .6, "y": 0}}


def _one(e):
    return {k: {a: [v] for a, v in q.items()} for k, q in e.items()}


def _key(t, s, e=_ease):
    return dict(t=t, s=s, **e)


def _hold(t, s):
    return {"t": t, "s": s, "h": 1}


def _end(s):
    return {"t": OP, "s": s}


def _c(h):
    return [round(v / 255, 3) for v in rgb(h)]


def _path(v, i=None, o=None):
    q = lambda p: [[round(float(x), 1), round(float(y), 1)] for x, y in p]
    z = [[0, 0]] * len(v)
    return {"ty": "sh", "ks": {"a": 0, "k": {"c": True, "v": q(v), "i": q(i) if i else z, "o": q(o) if o else z}}}


def _fill(c):
    return {"ty": "fl", "c": {"a": 0, "k": _c(c) + [1]}, "o": {"a": 0, "k": 100}, "r": 1}


def _line(c, w):
    return {"ty": "st", "c": {"a": 0, "k": _c(c) + [1]}, "o": {"a": 0, "k": 100}, "w": {"a": 0, "k": round(w, 1)}, "lc": 2, "lj": 2}


def _grad(p, q, stops):
    return {"ty": "gf", "o": {"a": 0, "k": 100}, "r": 1, "t": 1, "s": {"a": 0, "k": list(p)}, "e": {"a": 0, "k": list(q)},
            "g": {"p": len(stops), "k": {"a": 0, "k": [x for a, c in stops for x in [a] + _c(c)]}}}


def _group(paths, paint, p=(0, 0)):
    return {"ty": "gr", "it": [*paths, *paint, {"ty": "tr", "p": {"a": 0, "k": [round(p[0], 1), round(p[1], 1)]}, "a": {"a": 0, "k": [0, 0]},
                                                 "s": {"a": 0, "k": [100, 100]}, "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100}}]}


def _layer(name, shapes, p, s=None, o=None, r=None, a=(0, 0)):
    an = lambda v, d: {"a": 1, "k": v} if isinstance(v, list) and v and isinstance(v[0], dict) else {"a": 0, "k": d if v is None else v}
    return {"ddd": 0, "ty": 4, "nm": name, "sr": 1, "ks": {"o": an(o, 100), "r": an(r, 0), "p": an(p, [0, 0, 0]), "a": {"a": 0, "k": [a[0], a[1], 0]}, "s": an(s, [100, 100, 100])},
            "ao": 0, "shapes": shapes, "ip": 0, "op": OP, "st": 0, "bm": 0}


def letter_shapes(paths, top, low, h, vec):
    """Bitta harfning 3D ko'rinishi: tepadan pastga qatlamlar."""
    face, light, shade, wall, line, edge = vec
    e, n = h * .2, 9
    out = [_group(paths, [_grad((0, top), (0, low), list(face) if isinstance(face[0], tuple) else list(zip((0, .44, .5, 1), face)))]),
           _group(paths, [_line(light, h * .05)], (-h * .006, -h * .012)),
           _group(paths, [_line(shade, h * .075)], (h * .008, h * .014))]
    a, z = rgb(wall[0]), rgb(wall[1])
    for q in range(1, n + 1):
        c = "#%02x%02x%02x" % tuple(int(x + (y - x) * (q / n) ** .8) for x, y in zip(a, z))
        out.append(_group(paths, [_fill(c), _line(c, h * .07)], (e * .55 * q / n, e * q / n)))
    for c, w in ((line, .2), (edge, .25)):
        if not c:
            continue
        out += [_group(paths, [_line(c, h * w)], (e * .55 * q, e * q)) for q in (.5, 0, 1)]
    return out


def place_letters(text, box, fname, vec):
    """Har harf uchun (belgi, qatlam shakllari, x, y, balandlik)."""
    _, (a, b, c, d) = text_paths(text, fname)
    f = fonttools().TTFont(io.BytesIO(data(fname)))
    gs, cm, u = f.getGlyphSet(), f.getBestCmap(), 100 / f["head"].unitsPerEm
    z = min((box[2] - box[0]) / (c - a), (box[3] - box[1]) / (d - b))
    ox, oy, cur, out = (box[0] + box[2]) / 2 - z * (a + c) / 2, (box[1] + box[3]) / 2 - z * (b + d) / 2, 0, []
    cap = 70 * z
    for ch in text:
        if ord(ch) not in cm:
            continue
        if ch != " ":
            p, (x0, y0, x1, y1) = text_paths(ch, fname)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            sc = lambda q: [(x * z, y * z) for x, y in q]
            paths = [_path([((x - cx) * z, (y - cy) * z) for x, y in v], sc(i), sc(o)) for v, i, o in p]
            out.append((ch, letter_shapes(paths, (y0 - cy) * z, (y1 - cy) * z, cap, vec), ox + z * (cur + cx), oy + z * cy, cap))
        cur += gs[cm[ord(ch)]].width * u
    return out


def spark_layer(x, y, t, size=64):
    k = lambda i: size if i % 2 == 0 else size * .13
    star = _path([(k(i) * math.sin(i * math.pi / 4), -k(i) * math.cos(i * math.pi / 4)) for i in range(8)])
    return _layer("*", [_group([star], [_fill("#ffffff")])], [x, y, 0],
                  [_hold(0, [0, 0, 100]), _key(t, [0, 0, 100]), _key(t + 13, [100, 100, 100]), _key(t + 26, [0, 0, 100]), _end([0, 0, 100])], None,
                  [_key(t, [0], _one(_ease)), _key(t + 26, [60], _one(_ease)), _end([60])])


def tgs_pack(layers, dx=0, dy=0, scale=None):
    """layers: [(qatlam, chap chegara, o'ng chegara)]. 512x512 oynani .TGS qiladi."""
    out = []
    if scale:
        out.append({"ddd": 0, "ty": 3, "nm": "n", "sr": 1, "ks": {"o": {"a": 0, "k": 0}, "r": {"a": 0, "k": 0}, "p": {"a": 0, "k": [round(-dx * scale, 1), round(-dy * scale, 1), 0]},
                    "a": {"a": 0, "k": [0, 0, 0]}, "s": {"a": 0, "k": [round(scale * 100, 2)] * 2 + [100]}}, "ao": 0, "ip": 0, "op": OP, "st": 0, "bm": 0, "ind": 1})
    for l, a, b in layers:
        if not scale and (b < dx or a > dx + 512):
            continue
        l = json.loads(json.dumps(l))
        if scale:
            l["parent"] = 1
        else:
            p = l["ks"]["p"]
            for v in ([q["s"] for q in p["k"]] if p["a"] else [p["k"]]):
                v[0], v[1] = round(v[0] - dx, 1), round(v[1] - dy, 1)
        l["ind"] = len(out) + 1
        out.append(l)
    raw = json.dumps({"tgs": 1, "v": "5.5.2", "fr": 60, "ip": 0, "op": OP, "w": 512, "h": 512, "nm": "", "ddd": 0, "assets": [], "layers": out}, separators=(",", ":")).encode()
    raw = gzip.compress(raw, 9)
    if len(raw) > 64 * 1024:
        raise TemplateError("Yozuv juda uzun, qisqaroq yozing.")
    return raw


def vector_look(style, kind):
    """Uslubni vektorda chizsa bo'lsa, uning ranglari. Bo'lmasa None."""
    s = style_of(style)
    if s.get("vec"):
        return s["vec"]
    if kind != "e" or s["fill"][0] != "v" or s["font"] == "script.otf" or s["font"] in JOINED or s["fx"] not in ("none", "spark") or s.get("move") == "path":
        return None
    f = s["fill"][1:]
    mix = lambda a, c, k: "#%02x%02x%02x" % tuple(int(x + (y - x) * k) for x, y in zip(rgb(a), rgb(c)))
    face = tuple((round(i / (len(f) - 1), 3), c) for i, c in enumerate(f))
    line = s["ol"][1] if "ol" in s else None
    return face, mix(f[0], "#ffffff", .55), mix(f[-1], "#000000", .45), (mix(s["ex"], "#ffffff", .18), s["ex"]), line, s.get("edge") if s.get("edge") != line else None


def vector_text(text, style, kind, show=None):
    """Istalgan so'z: tiniq 3D emoji bo'laklari yoki bitta stiker (.TGS)."""
    s, look = style_of(style), vector_look(style, kind)
    text, fname = text.upper() if s.get("vec") or s.get("move") == "fly" else text, s["font"]
    if fname in LATIN_ONLY and any(ord(c) > 126 for c in text):
        fname = "fira.ttf"
    if kind == "e":
        lines, h = [text], 200
    else:
        lines, h = split_lines(text), 200
    size = []
    for l in lines:
        _, (a, b, c, d) = text_paths(l, fname)
        size.append(((c - a) / 70 * h, (d - b) / 70 * h))
    w = max(q[0] for q in size)
    if kind == "e":
        tiles = max(1, min(8, math.ceil((w + 110) / 512)))
        k = min(1, (512 * tiles - 110) / w) if tiles == 8 else min(1.35, (512 * tiles - 110) / w)
        W, H = 512 * tiles, 512
        boxes = [((W - w * k) / 2 - 10, 256 - size[0][1] * k / 2 - 16, (W + w * k) / 2 - 10, 256 + size[0][1] * k / 2 - 16)]
    else:
        W, H, y, boxes = w + 120, 0, 60, []
        for q in size:
            boxes.append(((W - q[0]) / 2 - 10, y, (W + q[0]) / 2 - 10, y + q[1]))
            y += q[1] + h * .5
        H = y
    let, under, n, stars = [], [], sum(len(l.replace(" ", "")) for l in lines), []
    r = random.Random(text)
    for l, box in zip(lines, boxes):
        for ch, shp, x, y, cap in place_letters(l, box, fname, look):
            t = 14 + int(len(let) * min(5, 46 / n))
            wave = 104 + int((x / W) * 34)
            pos = [_hold(0, [x, y, 0]), _hold(8, [x, y + cap * 1.1, 0]), _key(t, [x, y + cap * 1.1, 0]), _key(t + 14, [x, y - cap * .16, 0]), _key(t + 22, [x, y, 0]),
                   _key(wave, [x, y, 0]), _key(wave + 9, [x, y - cap * .14, 0]), _key(wave + 18, [x, y, 0]), _end([x, y, 0])]
            sc = [_hold(0, [100, 100, 100]), _hold(8, [55, 55, 100]), _key(t, [55, 55, 100]), _key(t + 14, [108, 108, 100]), _key(t + 22, [100, 100, 100]), _end([100, 100, 100])]
            op = [_key(0, [100], _one(_ease)), _hold(7, [0]), _key(t, [0], _one(_ease)), _hold(t + 6, [100]), _end([100])]
            rot, lo, hi = None, 0, 0
            if show:
                pos, sc, op, rot, dx = letter_show(x, y, len(let) / max(1, n - 1), cap, H, show, r.uniform(-1, 1))
                lo, hi = min(dx), max(dx)
            let.append((_layer(ch, shp[:3], pos, sc, op, rot), x + lo - cap * 1.1, x + hi + cap * 1.1))
            under.append((_layer(ch, shp[3:], pos, sc, op, rot), x + lo - cap * 1.1, x + hi + cap * 1.1))    # chegaralar qo'shni harfni yopmasin
            if len(let) % 3 == 1:
                stars.append((spark_layer(x + r.uniform(-.3, .3) * cap, y - r.uniform(.1, .5) * cap, r.randint(132, 148) if show else r.randint(92, 140), 60), x - 100, x + 100))
    layers = stars + let + under
    if kind == "e":
        return [tgs_pack(layers, 512 * i) for i in range(tiles)]
    k = 512 / max(W, H)
    return [tgs_pack(layers, (W - 512 / k) / 2, (H - 512 / k) / 2, k)]


# ================================================================ rasmdan tiniq emoji
CUTS = {"c": "✂️ Fonsiz", "o": "⭕ Doira", "f": "🖼 To'liq"}
# (tugma, stiker emojisi, rasm kattaligi). Yangilarini faqat oxiriga qo'shing: tartib raqami tugmalarda turadi
MOVES_E = [("🖼 Tinch", "🖼", 1), ("✨ Yaltirash", "✨", .98), ("🔄 Aylanish", "💫", .97), ("💓 Yurak urishi", "💓", .88),
           ("🎈 Suzish", "🎈", .86), ("🏀 Sakrash", "🏀", .8), ("🌟 Oltin nurlar", "🌟", .74), ("❄️ Qor", "❄️", .88), ("💖 Yurakchalar", "💖", .86),
           ("🎉 Bayram", "🎉", .88), ("🔥 Olov", "🔥", .76), ("🌈 Kamalak nur", "🌈", .76), ("💫 Yulduzlar", "⭐", .8), ("👑 Toj", "👑", .78),
           ("🌸 Gullar", "🌸", .84), ("💜 Neon", "💜", .77), ("🏅 Oltin chegara", "🏅", .84), ("⚪ Oq chegara", "🤍", .86)]
STICKER = 9                                                  # "bo'lak soni" o'rnida: 512 piksellik stiker
_cuts = {}


def cut_main(src, dst):
    """Alohida jarayonda ishlaydi: model xotirani band qilib turmasin. U2-Net (Apache-2.0)."""
    try:
        import numpy as np
        import onnxruntime as ort
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "onnxruntime"], check=True, timeout=400)
        import importlib
        importlib.invalidate_caches()
        import numpy as np
        import onnxruntime as ort
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1
    so.enable_cpu_mem_arena = so.enable_mem_pattern = False
    net = ort.InferenceSession(data("u2netp.onnx"), so, providers=["CPUExecutionProvider"])
    im = Image.open(src).convert("RGB")
    a = np.asarray(im.resize((320, 320), Image.LANCZOS)).astype("float32")
    a = (a / max(a.max(), 1) - [.485, .456, .406]) / [.229, .224, .225]
    p = net.run(None, {"x": a.transpose(2, 0, 1)[None].astype("float32")})[0][0, 0]
    p = (p - p.min()) / (p.max() - p.min() + 1e-6)
    Image.fromarray((p * 255).astype("uint8")).save(dst)


def cut_background(im):
    """Fonni olib tashlaydi. Uddalay olmasa: None."""
    try:
        with tempfile.TemporaryDirectory() as d:
            a, c = os.path.join(d, "a.png"), os.path.join(d, "m.png")
            im.convert("RGB").save(a)
            subprocess.run([sys.executable, os.path.abspath(__file__), "--cut", a, c], check=True, capture_output=True, timeout=500)
            m = Image.open(c).convert("L").resize(im.size, Image.BICUBIC)
        # chet qat'iyroq, lekin silliq bo'lsin
        m = m.filter(ImageFilter.GaussianBlur(max(1, im.width / 320))).point(lambda v: max(0, min(255, int((v - 96) * 255 / 74))))
        share = sum(m.resize((40, 40), Image.BOX).getdata()) / 255 / 1600
        if not .02 < share < .97:
            return None
        big = m.point(lambda v: 255 if v > 128 else 0)           # mayda ajralgan bo'laklarni tashlaymiz
        small = big.resize((160, 160), Image.BOX).point(lambda v: 255 if v > 100 else 0)
        best, px = None, small.load()
        for y in range(160):
            for x in range(160):
                if px[x, y] == 255:
                    ImageDraw.floodfill(small, (x, y), 100)
                    n = small.histogram()[100]
                    if best is None or n > best[0]:
                        best = (n, small.point(lambda v: 255 if v == 100 else 0))
                    small = small.point(lambda v: 50 if v == 100 else v)
                    px = small.load()
        keep = best[1].filter(ImageFilter.MaxFilter(5)).resize(im.size, Image.BILINEAR)
        out = im.convert("RGBA")
        out.putalpha(ImageChops.multiply(m, keep.point(lambda v: min(255, v * 3))))
        return out
    except Exception:
        log.exception("Fon qirqilmadi")
        return None


def shaped(raw, cut, square=True):
    """Rasmni tanlangan ko'rinishga keltiradi va chetidagi bo'sh joyni olib tashlaydi."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
    im = im.convert("RGBA")
    im.thumbnail((1280, 1280), Image.LANCZOS)
    clear = im.getchannel("A").getextrema()[0] > 250
    if cut == "c":
        if clear:
            key = zlib.crc32(raw)
            if key not in _cuts:
                while len(_cuts) >= 6:
                    _cuts.pop(next(iter(_cuts)))
                p = cut_background(im)
                if p is None:
                    return None
                q = io.BytesIO()
                p.save(q, "PNG")
                _cuts[key] = q.getvalue()
            im = Image.open(io.BytesIO(_cuts[key])).convert("RGBA")
        if im is None:
            return None
    elif cut == "o":
        q = min(im.size)
        im = ImageOps.fit(im, (q, q), Image.LANCZOS, centering=(.5, .35))
        m = Image.new("L", (q * 2, q * 2))
        ImageDraw.Draw(m).ellipse((2, 2, q * 2 - 3, q * 2 - 3), fill=255)
        im.putalpha(ImageChops.multiply(m.resize((q, q), Image.LANCZOS), im.getchannel("A")))
    bb = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    im = im.crop(bb) if bb else im
    if not square:
        return im
    q = max(im.size)
    out = Image.new("RGBA", (q, q))
    out.paste(im, ((q - im.width) // 2, (q - im.height) // 2))
    return out


def shaped_png(raw, cut):
    """Uslub ramkasi uchun qirqilgan rasm. To'liq kadrning burchagi yumaloqlanadi."""
    im = shaped(raw, cut, cut != "f") or shaped(raw, "o")
    if cut == "f":
        m = Image.new("L", im.size)
        ImageDraw.Draw(m).rounded_rectangle((1, 1, im.width - 2, im.height - 2), min(im.size) // 9, fill=255)
        im.putalpha(ImageChops.multiply(m, im.getchannel("A")))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def crisp(im, w, h):
    """Kichraytiradi va mayda chiziqlarini tiniqlashtiradi."""
    p = im.convert("RGBa").resize((w, h), Image.LANCZOS, reducing_gap=3).convert("RGBA")
    a = p.getchannel("A")
    bg = Image.new("RGB", p.size, tuple(int(v) for v in ImageStat.Stat(p.convert("RGB"), a.point(lambda v: 255 if v > 200 else 0)).mean) if a.getextrema()[1] > 200 else (0, 0, 0))
    bg.paste(p.convert("RGB"), (0, 0), a.point(lambda v: 255 if v > 8 else 0))      # shaffof joy chetni qoraytirmasin
    q = ImageEnhance.Color(bg.filter(ImageFilter.UnsharpMask(.8, 85, 1))).enhance(1.06)
    q.putalpha(a)
    return q


def grow(a, px):
    """Shakl chetini silliq kengaytiradi."""
    return a.filter(ImageFilter.GaussianBlur(px / 1.6)).point(lambda v: 255 if v > 14 else 0).filter(ImageFilter.GaussianBlur(max(.6, px * .12)))


def wheel(cols, size=160):
    """Aylana bo'ylab o'zgaradigan rang."""
    cols, im = [rgb(c) for c in cols], Image.new("RGB", (size, size))
    px = im.load()
    for y in range(size):
        for x in range(size):
            k = (math.atan2(y - size / 2, x - size / 2) / math.tau % 1) * len(cols)
            p, q, z = cols[int(k) % len(cols)], cols[(int(k) + 1) % len(cols)], k % 1
            px[x, y] = tuple(int(u + (v - u) * z) for u, v in zip(p, q))
    return im


class Still:
    """Rasm: emoji yoki stiker uchun, tanlangan effekti bilan."""

    def __init__(self, im, size, move, room=1):
        self.W = self.H = S = size
        self.m = move
        q = int(size * min(room, MOVES_E[move][2]))
        self.im = crisp(im, q, q)
        e, r = (S - q) / 2, random.Random(7)
        lay = self.lay = Lettering.__new__(Lettering)
        lay.s = dict(fx={7: "snow", 8: "heart", 9: "confetti", 10: "fire", 14: "flower"}.get(move, "none"))
        lay.W, lay.H, lay.fs, lay.box = S, S, S * {7: .62, 8: .62, 9: .72, 10: .42}.get(move, .46), (int(e), int(e), int(S - e), int(S - e))
        lay.pts = [(S / 2 + S * .4 * math.sin(i * 1.05 + .5), S / 2 - S * .4 * math.cos(i * 1.05 + .5), r.random(), r.uniform(.7, 1)) for i in range(6)]
        m = {7: 16, 8: 18, 9: 20}.get(move, 8)
        lay.rain = [((i + r.uniform(.15, .85)) / m * S, r.random(), r.uniform(.65, 1), r.choice((-1, 1))) for i in range(m)]
        self.back = None
        if move in (10, 11, 15, 16, 17):
            a = Image.new("L", (S, S))
            a.paste(self.im.getchannel("A"), (int(e), int(e)))
            self.edge = grow(a, S * (.055 if move in (16, 17) else .03))
            self.rim = grow(a, S * .072) if move in (16, 17) else None
            self.halo = self.edge.filter(ImageFilter.GaussianBlur(S * .05)).point(lambda v: min(255, int(v * 1.5)))
            if move == 11:
                self.colors = wheel(["#ff3b5c", "#ffb300", "#ffe95c", "#2fe07a", "#2fb5ff", "#9b5cff", "#ff5fc4"])
            elif move == 16:
                self.colors = wheel(["#fff6c8", "#e9a92a", "#a8690c", "#ffd95e", "#fff6c8", "#d08a16", "#a8690c", "#ffdf7a"])

    def _tint(self, col, mask):
        im = (Image.new("RGB", (self.W, self.H), rgb(col)) if isinstance(col, str) else col).convert("RGBA")
        im.putalpha(mask)
        return im

    def _spin(self, t):
        q = int(self.W * 1.5)
        w = self.colors.rotate(-360 * t, Image.BILINEAR).resize((q, q), Image.BILINEAR)
        z = (q - self.W) // 2
        return w.crop((z, z, z + self.W, z + self.W))

    def _shine(self, im, t, power=175):
        S = self.W
        x = (-.4 + 2 * min(1, t / .6)) * im.width
        band, w = Image.new("L", im.size), im.width * .14
        ImageDraw.Draw(band).polygon([(x, 0), (x + w, 0), (x + w - S * .5, S), (x - S * .5, S)], fill=power)
        lit = Image.new("RGBA", im.size, (255, 255, 255, 0))
        lit.putalpha(ImageChops.multiply(band.filter(ImageFilter.GaussianBlur(S * .02)), im.getchannel("A")))
        im = im.copy()
        im.alpha_composite(lit)
        return im

    def frame(self, t):
        S, m, im = self.W, self.m, self.im
        out, x, y, rot, wave = Image.new("RGBA", (S, S)), S / 2, S / 2, 0, math.sin(math.tau * t)
        if m == 1:
            im = self._shine(im, t)
        elif m == 2:
            im = im.resize((max(2, int(im.width * max(.04, abs(math.cos(math.tau * t))))), im.height), Image.LANCZOS)
        elif m == 3:
            v = (t * 2) % 1
            k = 1 + .12 * (math.sin(math.pi * v / .3) if v < .3 else .5 * math.sin(math.pi * (v - .3) / .25) if v < .55 else 0)
            im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        elif m == 4:
            y, rot = y - S * .045 * wave, 7 * math.sin(math.tau * (t + .2))
        elif m == 5:
            v = abs(wave)
            sq = max(0, 1 - v * 4) * .1
            im = im.resize((int(im.width * (1 + sq)), int(im.height * (1 - sq))), Image.LANCZOS)
            y = S - im.height / 2 - S * .01 - S * .17 * v
        elif m == 6:
            d, c = ImageDraw.Draw(out), S / 2
            glow = Image.new("L", (S, S))
            ImageDraw.Draw(glow).ellipse((S * .08, S * .08, S * .92, S * .92), fill=170)
            out.alpha_composite(self._tint("#ffcf4a", glow.filter(ImageFilter.GaussianBlur(S * .05))))
            for k in range(16):
                a, R = math.tau * (k / 16 + t / 8), S * (.5 if k % 2 else .445)
                d.polygon([(c + S * .33 * math.cos(a - .12), c + S * .33 * math.sin(a - .12)), (c + R * math.cos(a), c + R * math.sin(a)),
                           (c + S * .33 * math.cos(a + .12), c + S * .33 * math.sin(a + .12))], fill=(255, 205, 58, 255) if k % 2 else (255, 164, 28, 255))
        elif m == 10:
            out.alpha_composite(self._tint("#ff7a14", self.halo.point(lambda v: int(v * (.75 + .2 * math.sin(math.tau * 3 * t))))))
            y += S * .06
        elif m == 11:
            c = self._spin(t)
            out.alpha_composite(self._tint(c, self.halo))
            out.alpha_composite(self._tint(c, self.edge))
        elif m == 15:
            k = .72 + .28 * math.sin(math.tau * 2 * t)
            k = .2 if .60 < t < .64 or .68 < t < .70 else k
            out.alpha_composite(self._tint("#ff2fd6", self.halo.point(lambda v: int(v * k))))
            out.alpha_composite(self._tint("#ff9bef" if k > .5 else "#a0438f", self.edge))
        elif m == 16:
            out.alpha_composite(self._tint("#5e3400", self.rim))
            out.alpha_composite(self._tint(self._spin(t), self.edge))
        elif m == 17:
            shadow = self.rim.filter(ImageFilter.GaussianBlur(S * .012)).point(lambda v: int(v * .5))
            out.alpha_composite(self._tint("#1a2233", shadow))
            out.alpha_composite(self._tint("#ffffff", self.edge))
            im = self._shine(im, t, 150)
        elif m == 13:
            y += S * .1
        orbit = [(math.tau * (t + i / 6), i) for i in range(6)] if m == 12 else []

        def star(a, i):
            k = .75 + .25 * math.sin(a)
            stamp(out, sprite("star", S * (.26 if i % 2 else .19) * k, "#ffe27a" if i % 2 else "#ffffff"), S / 2 + S * .43 * math.cos(a), S / 2 + S * .17 * math.sin(a) - S * .2 * math.cos(a), 60 * t)
        for a, i in orbit:
            if math.sin(a) < 0:
                star(a, i)
        if self.lay.s["fx"] != "none":
            self.lay._fx(out, t, front=False)
        stamp(out, im, x, y, rot)
        for a, i in orbit:
            if math.sin(a) >= 0:
                star(a, i)
        if self.lay.s["fx"] != "none":
            self.lay._fx(out, t, front=True)
        if m == 13:
            stamp(out, sprite("crown", S * .36), S / 2, S * .17 - abs(wave) * S * .03, 5 * wave)
        if m in (6, 13, 16):
            for px, py, ph, z in self.lay.pts[:4]:
                v = (t + ph) % 1
                if v < .4:
                    stamp(out, sprite("star", S * .17 * z * math.sin(math.pi * v / .4)), px, py, 60 * v)
        return out


def picture_emoji(raw, n, cut, move, show=None):
    """n x n bo'lak emoji. Tinch bo'lsa yo'qotishsiz PNG, aks holda video. (bo'laklar, video-mi)."""
    im = shaped(raw, cut) or shaped(raw, "f" if 1 < n < STICKER else "o")
    if n == STICKER:
        if move or show:
            s = Still(im, 512, move, .93 if show else 1)
            return make_videos(Show(s, *show) if show else s, 0), True
        p, b = crisp(im, 512, 512), io.BytesIO()
        p.save(b, "WEBP", lossless=True)
        if b.tell() > 500_000:
            b = io.BytesIO()
            p.save(b, "WEBP", quality=94, method=6)
        return [b.getvalue()], False
    if move == 0 and not show:
        big = crisp(im, 100 * n, 100 * n)
        out = []
        for y in range(n):
            for x in range(n):
                t = big.crop((100 * x, 100 * y, 100 * x + 100, 100 * y + 100))
                if t.getchannel("A").getextrema()[1] < 6:          # bo'm-bo'sh bo'lakni Telegram qabul qilmasligi mumkin
                    t.putpixel((50, 50), (128, 128, 128, 6))
                b = io.BytesIO()
                t.save(b, "PNG", optimize=True)
                out.append(b.getvalue())
        return out, False
    s = Still(im, 100 * n if n > 1 else 200, move, .93 if show else 1)
    s = Show(s, *show) if show else s
    total = getattr(s, "n", N)
    with tempfile.TemporaryDirectory() as d:
        paths = [os.path.join(d, f"{i}.raw") for i in range(n * n)]
        files = [open(p, "wb") for p in paths]
        for i in range(total):
            f = s.frame(i / total)
            if n == 1:
                f = f.resize((100, 100), Image.LANCZOS)
            for k, h in enumerate(files):
                x, y = k % n * 100, k // n * 100
                h.write(f.crop((x, y, x + 100, y + 100)).tobytes())
        for h in files:
            h.close()
        return [encode(p, 100, 100, 63_000, crfs=(14, 22, 30, 40, 50, 60)) for p in paths], True


def picture_preview(raw, n):
    """Uch xil ko'rinish yonma-yon. (JPEG, bor ko'rinishlar)."""
    n = 1 if n == STICKER else n
    im = Image.new("RGB", (1200, 470), (24, 34, 58))
    d = ImageDraw.Draw(im)
    ok = []
    for i, k in enumerate("cof"):
        x = 400 * i
        d.rounded_rectangle((x + 10, 10, x + 390, 460), 24, fill=(38, 52, 84))
        d.text((x + 200, 42), CUTS[k].split(" ", 1)[1], font=font("mont.ttf", 26), fill=(255, 205, 60), anchor="mm")
        p = shaped(raw, k)
        if p is None:
            d.text((x + 200, 240), "fonni ajrata\nolmadim", font=font("mont.ttf", 24), fill=(215, 226, 248), anchor="mm", align="center")
            continue
        ok.append(k)
        q = crisp(p, max(200, 100 * n), max(200, 100 * n)).resize((360, 360), Image.LANCZOS)
        im.paste(q, (x + 20, 80), q)
        for g in range(1, n):
            z = 360 * g // n
            d.line((x + 20 + z, 80, x + 20 + z, 440), fill=(38, 52, 84), width=3)
            d.line((x + 20, 80 + z, x + 380, 80 + z), fill=(38, 52, 84), width=3)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=92)
    return b.getvalue(), ok


def effects_preview(raw, cut, ids):
    """Hamma effektlar shu rasmning o'zida, raqamlangan."""
    im0 = shaped(raw, cut) or shaped(raw, "o")
    im0.thumbnail((420, 420), Image.LANCZOS)
    cols, c = 6, 200
    rows = -(-len(ids) // cols)
    im = Image.new("RGB", (cols * c, rows * (c + 34)), (24, 34, 58))
    d = ImageDraw.Draw(im)
    for k, i in enumerate(ids):
        x, y = k % cols * c, k // cols * (c + 34)
        d.rounded_rectangle((x + 5, y + 5, x + c - 5, y + c + 29), 18, fill=(44, 62, 96))
        p = Still(im0, 170, i).frame(.3)
        im.paste(p, (x + 15, y + 12), p)
        d.text((x + c / 2, y + c + 8), MOVES_E[i][0].split(" ", 1)[1], font=font("mont.ttf", 17), fill=(255, 205, 60), anchor="mm")
    b = io.BytesIO()
    im.save(b, "JPEG", quality=92)
    return b.getvalue()


# ================================================================ videodan
SHAPES = [("⭕ Doira", "🎬"), ("🏅 Oltin ramka", "⭐"), ("❤️ Yurak", "❤️"), ("🎞 To'liq kadr", "🎬"), ("✂️ Faqat yozuvni qirqib olish", "✂️")]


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
    if shape == 4:
        cut = CutText(raw, kind, seconds)
        return make_videos(cut, cut.tiles)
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


# ================================================================ namunadan o'rganish
_lottie_lock = threading.Lock()


def lottie():
    """.TGS (Telegramning vektorli emojilari) ni ochadigan kutubxona."""
    with _lottie_lock:
        try:
            from rlottie_python import LottieAnimation
        except ImportError:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rlottie-python"], check=True, timeout=300)
            import importlib
            importlib.invalidate_caches()
            from rlottie_python import LottieAnimation
        return LottieAnimation


def tgs_frames(raw, fps, side):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "a.tgs")
        with open(p, "wb") as f:
            f.write(raw)
        a = lottie().from_tgs(p)
        total, rate = a.lottie_animation_get_totalframe(), a.lottie_animation_get_framerate() or 60
        w, h = a.lottie_animation_get_size()
        k = side / max(w, h)
        w, h = max(1, round(w * k)), max(1, round(h * k))
        out = []
        for i in range(max(1, min(int(total / rate * fps), 3 * fps))):
            im = a.render_pillow_frame(frame_num=min(total - 1, int(i * rate / fps)), width=w, height=h)
            out.append(Image.frombytes("RGBa", im.size, im.tobytes()).convert("RGBA"))
        return out


class Sample:
    """Namuna (video, GIF, video-stiker yoki rasm)dan yozuvni fonidan ajratadi."""

    def __init__(self, raw, fps=6, side=480, seconds=None):
        self.dir = tempfile.TemporaryDirectory()
        self.speed = 2.85 / (seconds + .4) if seconds and 3 <= seconds <= 5 else 1
        self.still = self.list = None
        if isinstance(raw, list) and len(raw) == 1:
            raw = raw[0]
        if isinstance(raw, list):                            # ketma-ket emojilardan yig'ilgan so'z
            parts = [Sample(x, fps, 200) for x in raw]
            n = max(p.count for p in parts)
            self.list = []
            for i in range(n):
                fr = [p.cut(i % p.count) for p in parts]
                fr = [f.resize((max(1, round(f.width * 160 / f.height)), 160)) for f in fr]
                row = Image.new("RGBA", (sum(f.width for f in fr), 160))
                x = 0
                for f in fr:
                    row.paste(f, (x, 0))
                    x += f.width
                self.list.append(row)
        elif raw[:2] == b"\x1f\x8b":
            self.list = tgs_frames(raw, fps, min(side, 360))
        if self.list:
            self.size, self.count, self.alpha, self.bg = self.list[0].size, len(self.list), True, None
            return
        try:
            im = Image.open(io.BytesIO(raw))
            if getattr(im, "n_frames", 1) > 1 and im.format != "WEBP":
                raise OSError("harakatli")
            im = ImageOps.exif_transpose(im).convert("RGBA")
            im.thumbnail((side, side))
            self.still, self.size, self.count = im, im.size, 1
        except OSError:
            src, self.path = os.path.join(self.dir.name, "in"), os.path.join(self.dir.name, "f.raw")
            with open(src, "wb") as f:
                f.write(raw)
            dec = ["-c:v", "libvpx-vp9"] if raw[:4] == b"\x1aE\xdf\xa3" else []     # webm: shaffofligi saqlansin
            vf = f"scale={side}:{side}:force_original_aspect_ratio=decrease:force_divisible_by=2"
            one = os.path.join(self.dir.name, "o.png")
            try:
                subprocess.run([ffmpeg_path(), "-y", "-v", "error", *dec, "-i", src, "-vf", vf, "-frames:v", "1", one], check=True, capture_output=True, timeout=300)
            except subprocess.CalledProcessError:
                dec = []                                                   # VP8 webm
                subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-i", src, "-vf", vf, "-frames:v", "1", one], check=True, capture_output=True, timeout=300)
            self.size = Image.open(one).size
            subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-threads", "1", *dec, "-t", "6", "-i", src, "-an", "-vf",
                            f"setpts={self.speed:.4f}*(PTS-STARTPTS),fps={fps},{vf},setsar=1", "-t", "2.9", "-f", "rawvideo", "-pix_fmt", "rgba", self.path],
                           check=True, capture_output=True, timeout=600)
            self.count = os.path.getsize(self.path) // (self.size[0] * self.size[1] * 4)
        if not self.count:
            raise ValueError("Namunada kadr yo'q")
        first = self.raw(self.count - 1)
        self.alpha = first.getchannel("A").getextrema()[0] < 60
        self.bg = None
        if not self.alpha:
            self._background()

    def raw(self, i):
        if self.still:
            return self.still
        if self.list:
            return self.list[i]
        w, h = self.size
        with open(self.path, "rb") as f:
            f.seek(i * w * h * 4)
            return Image.frombytes("RGBA", (w, h), f.read(w * h * 4))

    def _background(self):
        """Fon: burchaklar rangidan silliq o'tish. Rang-barang fonda to'xtaydi."""
        im = self.raw(self.count - 1).convert("RGB")
        w, h = self.size
        q = max(4, min(w, h) // 14)
        cor = [im.crop(b).resize((1, 1), Image.BOX).getpixel((0, 0)) for b in ((0, 0, q, q), (w - q, 0, w, q), (0, h - q, q, h), (w - q, h - q, w, h))]
        small = Image.new("RGB", (2, 2))
        small.putdata(cor)
        self.bg = small.resize((w, h), Image.BILINEAR)
        d = self._diff(im)
        rim = [d.getpixel((x, y)) for x in range(0, w, 4) for y in (1, h - 2)] + [d.getpixel((x, y)) for y in range(0, h, 4) for x in (1, w - 2)]
        if sum(v > 30 for v in rim) > len(rim) * .08:
            raise ValueError("FON")

    def _diff(self, im):
        a, b, c = ImageChops.difference(im.convert("RGB"), self.bg).split()
        return ImageChops.lighter(ImageChops.lighter(a, b), c)

    def cut(self, i, lo=24, hi=56):
        """i-kadr, foni shaffof."""
        im = self.raw(i)
        if self.alpha:
            return im
        im = im.copy()
        im.putalpha(self._diff(im).point(lambda v: 0 if v < lo else 255 if v > hi else int((v - lo) * 255 / (hi - lo))))
        return im


class CutText:
    """Namunadagi yozuvning o'zi, fonsiz, harakati bilan."""

    def __init__(self, raw, kind, seconds):
        self.s = Sample(raw, FPS, 512, seconds)
        self.n = max(1, self.s.count)
        box = None
        for i in range(0, self.n, 3):
            b = self.s.cut(i).getchannel("A").point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MinFilter(3)).getbbox()
            if b:
                box = b if box is None else (min(b[0], box[0]), min(b[1], box[1]), max(b[2], box[2]), max(b[3], box[3]))
        if not box:
            raise ValueError("FON")
        w, h = self.s.size
        self.box = (max(0, box[0] - 8), max(0, box[1] - 8), min(w, box[2] + 8), min(h, box[3] + 8))
        bw, bh = self.box[2] - self.box[0], self.box[3] - self.box[1]
        self.tiles = max(1, min(6, round(bw / bh))) if kind == "e" else 0
        if self.tiles:
            self.W, self.H = 200 * self.tiles, 200
        else:
            k = 512 / max(bw, bh)
            self.W, self.H = max(2, round(bw * k / 2) * 2), max(2, round(bh * k / 2) * 2)
        if self.n == 1:
            self.n = N

    def frame(self, t):
        im = ImageOps.contain(self.s.cut(min(self.s.count - 1, int(t * self.n + .5))).crop(self.box), (self.W, self.H), Image.LANCZOS)
        out = Image.new("RGBA", (self.W, self.H))
        out.paste(im, ((self.W - im.width) // 2, (self.H - im.height) // 2))
        return out


def _main_color(px):
    """Eng ko'p uchraydigan rang va ulushi."""
    bins = {}
    for p in px:
        bins.setdefault((p[0] >> 5, p[1] >> 5, p[2] >> 5), []).append(p)
    best = max(bins.values(), key=len)
    c = tuple(sum(p[i] for p in best) // len(best) for i in range(3))
    near = [p for p in px if _far(p, c) < 40]
    return tuple(sum(p[i] for p in near) // len(near) for i in range(3)) if near else c, sum(_far(p, c) < 60 for p in px) / len(px)


def _far(a, b):
    return max(abs(a[i] - b[i]) for i in range(3))


def _pose(mask):
    """Shaklning markazi, kattaligi va qiyaligi."""
    w, h = mask.size
    n = sx = sy = xx = yy = xy = 0
    for i, v in enumerate(mask.getdata()):
        if v:
            y, x = divmod(i, w)
            n, sx, sy, xx, yy, xy = n + 1, sx + x, sy + y, xx + x * x, yy + y * y, xy + x * y
    if n < 20:
        return None
    cx, cy = sx / n, sy / n
    a, b, c = xx / n - cx * cx, yy / n - cy * cy, xy / n - cx * cy
    far = math.hypot(a - b, 2 * c) / max(1e-6, a + b)
    return cx, cy, math.sqrt(a + b), math.degrees(.5 * math.atan2(2 * c, a - b)), far


def motion(s):
    """Namunaning umumiy harakatini 8 nuqtada o'lchaydi. Sezilarli bo'lmasa: None."""
    pose = []
    for i in range(KEYS):
        m = s.cut(int(i * s.count / KEYS), 36, 44).getchannel("A").point(lambda v: 255 if v > 140 else 0)
        m.thumbnail((110, 110))
        pose.append(_pose(m))
    if any(p is None for p in pose):
        return None
    mid = lambda v: sorted(v)[len(v) // 2]
    y0, r0 = mid([p[1] for p in pose]), mid([p[2] for p in pose])
    turn = [0.0] * KEYS
    if min(p[4] for p in pose) > .25:                    # dumaloq shaklning burilishini bilib bo'lmaydi
        base = pose[0][3]
        turn = [(p[3] - base + 90) % 180 - 90 for p in pose]
        m0 = mid(turn)
        turn = [v - m0 for v in turn]
        if max(map(abs, turn)) > 45:
            turn = [0.0] * KEYS
    pts = [((y0 - p[1]) / r0 * .8, p[2] / r0 - 1, -v) for p, v in zip(pose, turn)]
    if max(abs(a) for a, _, _ in pts) < .05 and max(abs(b) for _, b, _ in pts) < .04 and max(abs(c) for _, _, c in pts) < 2.5:
        return None
    q = lambda v, top: B36[18 + max(-17, min(17, round(v / top * 17)))]
    return "".join(q(a, .5) + q(b, .5) + q(c, 45) for a, b, c in pts)


def learn(raw):
    """Namunaning ranglari, chegarasi va harakatidan uslub kodini tuzadi."""
    s = Sample(raw)
    cover, boxes = [], []
    for i in range(s.count):
        m = s.cut(i, 36, 44).getchannel("A").point(lambda v: 255 if v > 140 else 0)
        cover.append(m.histogram()[255])
        boxes.append(m.getbbox())
    top = max(cover)
    if top < 60:
        raise ValueError("FON")
    path = None
    if s.count >= KEYS and min(cover) >= top * .4:
        path = motion(s)
    pick = max((i for i in range(s.count) if cover[i] > top * .6), key=lambda i: i)
    if s.count > 3 and min(cover) < top * .4:
        move = "f"
    else:
        ys = [b[1] for b in boxes if b]
        move = "m" if path else "w" if s.count > 1 and max(ys) - min(ys) > 2 else "n" if s.count > 1 else "w"
    im = s.cut(pick, 36, 44)
    mask = im.getchannel("A").point(lambda v: 255 if v > 140 else 0)
    if not s.alpha:                                      # fonga yaqin rangli chegara (qora va h.k.) teshik bo'lib qolmasin
        hole = ImageOps.expand(mask, 1)
        ImageDraw.floodfill(hole, (0, 0), 128)
        hole = hole.crop((1, 1, mask.width + 1, mask.height + 1)).point(lambda v: 0 if v == 128 else 255)
        mask = ImageChops.darker(hole, s._diff(im).point(lambda v: 255 if v > 14 else 0))
    im, mask = im.crop(boxes[pick]), mask.crop(boxes[pick])
    k = min(4, (90000 / max(1, im.width * im.height)) ** .5)
    size = (max(8, int(im.width * k)), max(8, int(im.height * k)))
    im = im.convert("RGB").resize(size, Image.BICUBIC)
    cur = ImageOps.expand(mask.resize(size, Image.BICUBIC).point(lambda v: 255 if v > 127 else 0), 2)
    im = ImageOps.expand(im, 2)
    px = list(im.getdata())
    depth = [0] * len(px)
    level = 0
    while level < 60 and cur.getbbox():                  # chetdan ichkariga qatlamlar
        level += 1
        for i, v in enumerate(cur.getdata()):
            if v:
                depth[i] = level
        cur = cur.filter(ImageFilter.MinFilter(3))
    segs = []
    for d in range(1, max(2, int(level * .75)) + 1):
        ring = [p for p, q in zip(px, depth) if q == d]
        if len(ring) < 12:
            break
        c, share = _main_color(ring)
        if share < .42:
            continue
        if segs and _far(segs[-1][0], c) < 75:
            segs[-1][2] = d
        else:
            segs.append([c, d, d])
    segs = [g for i, g in enumerate(segs) if g[2] > g[1] or i == 0] or [[_main_color([p for p, q in zip(px, depth) if q])[0], 1, level]]
    inner = [(i, p) for i, (p, q) in enumerate(zip(px, depth)) if q > max(1, level * .12)]
    if not s.alpha and len(segs) > 2:                    # tashqi nur: fon bilan keyingi rang aralashmasi
        bg = s.bg.resize((1, 1), Image.BOX).getpixel((0, 0))
        if all(min(b, n) - 8 <= c <= max(b, n) + 8 for b, c, n in zip(bg, segs[0][0], segs[1][0])):
            segs.pop(0)
    edge = outline = None
    if len(segs) >= 3:
        edge, outline = segs[0][0], segs[1][0]
        width = segs[1][2] - segs[1][1] + 1
    else:
        outline = segs[0][0]
        width = segs[0][2]
        if len(segs) == 2 and segs[0][2] - segs[0][1] + 1 <= max(2, level * .16):      # ingichka chet, keyin asosiy chegara
            rest = [p for _, p in inner if _far(p, segs[1][0]) > 75]
            if len(rest) > len(inner) * .18:
                edge, outline, width = segs[0][0], segs[1][0], segs[1][2] - segs[1][1] + 1
    # chegara rangi eng zich joylashgan qatlam: undan tashqarisi chet chizig'i va nur, ichkarisi harf
    best, rings = (0, 1), []
    for d in range(1, max(2, int(level * .7)) + 1):
        g = [p for p, q in zip(px, depth) if q == d]
        if len(g) > 12:
            far = [p for p in g if _far(p, outline) > 75]
            rings.append((d, len(far) / len(g), far))
            best = max(best, (1 - len(far) / len(g), d), key=lambda x: x[0])
    if width and best[0] > .6:
        outline = _main_color([p for p, q in zip(px, depth) if q == best[1] and _far(p, outline) <= 75])[0]
    inner = [(i, p) for i, (p, q) in enumerate(zip(px, depth)) if q > max(best[1], level * .12)] or inner
    fill = [(i, p) for i, p in inner if _far(p, outline) > 75]
    if len(fill) < len(inner) * .12:                     # chegarasiz, bir rangli yozuv
        fill, edge, width = inner, None, 0
        outline = tuple(v * 3 // 10 for v in _main_color([p for _, p in inner])[0])
    if edge is None and width:                           # ingichka chet chizig'i (atrofida nuri bo'lsa ham)
        rim = [far for d, share, far in rings if d < best[1] and share > .6]
        if rim:
            edge = _main_color(rim[-1])[0]
    if edge is not None and _far(edge, outline) < 60:
        edge = None
    ys = sorted(i // im.width for i, _ in fill)
    at = lambda q: ys[int((len(ys) - 1) * q)]
    cols = []
    for lo, hi in ((0, at(.22)), (at(.38), at(.62)), (at(.8), im.height)):
        part = [p for i, p in fill if lo <= i // im.width <= hi] or [p for _, p in fill]
        base = _main_color(part)[0]
        part = [p for p in part if _far(p, base) < 45] or part
        cols.append(tuple(sorted(p[j] for p in part)[len(part) // 2] for j in range(3)))
    hues = [0] * 12
    for _, p in fill:
        h, q, v = colorsys.rgb_to_hsv(*(x / 255 for x in p))
        if q > .4 and v > .4:
            hues[int(h * 11.999)] += 1
    kind = "r" if sum(h > len(fill) * .07 for h in hues) >= 5 else "v"
    hx = lambda c: "%02x%02x%02x" % tuple(c)
    w = max(2, min(8, round(width / max(6, level) * 9))) if width else 0
    return f"{move}0{kind}" + "".join(map(hx, cols)) + hx(outline) + hx(edge or (255, 255, 255)) + str(w) + ("1" if edge else "0") + "|" + (path or "")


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


def encode(src, w, h, limit, rates=None, crfs=(26, 36, 46, 56, 63)):
    out = src + ".webm"
    blob, need = b"", 0
    for crf, rate in [(30, f"{k}k") for k in rates] if rates else [(c, "0") for c in crfs]:
        if not rates and crf < need and crf != crfs[-1]:     # foydasiz urinishlarni tashlab o'tamiz
            continue
        subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(FPS),
                        "-i", src, "-an", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", str(crf), "-b:v", rate,
                        "-deadline", "good", "-cpu-used", "5", "-threads", "1", "-auto-alt-ref", "0", out],
                       check=True, capture_output=True, timeout=600)
        with open(out, "rb") as f:
            blob = f.read()
        if len(blob) <= limit:
            break
        need = crf + 7 * math.log2(len(blob) / limit)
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
        total = getattr(scene, "n", N)
        for i in range(total):
            im = scene.frame(i / total)
            if not tiles:
                files[0].write(im.tobytes())
                continue
            im = im.resize((100 * tiles, 100), Image.LANCZOS)
            a = im.getchannel("A")
            im = im.filter(ImageFilter.UnsharpMask(.7, 60, 1))
            im.putalpha(a)
            for k, f in enumerate(files):
                f.write(im.crop((100 * k, 0, 100 * k + 100, 100)).tobytes())
        for f in files:
            f.close()
        w, h = (100, 100) if tiles else (scene.W, scene.H)
        return [encode(p, w, h, 63_000 if tiles else 250_000, crfs=(26, 32, 38, 44, 50, 56, 63) if isinstance(scene, Show) and not tiles else (16, 26, 36, 46, 56, 63)) for p in paths]


def sign(blob, style):
    """Tayyor stiker ichiga uslub kodini yozadi: keyin o'sha stiker yuborilsa, uslub aynan tiklanadi."""
    mark = f"SB1:{str(style).removeprefix('S:')};"
    try:
        if blob[:2] == b"\x1f\x8b":
            d = json.loads(gzip.decompress(blob))
            d["nm"] = mark
            out = gzip.compress(json.dumps(d, separators=(",", ":"), ensure_ascii=False).encode(), 9)
            return out if len(out) <= 64 * 1024 else blob
        with tempfile.TemporaryDirectory() as t:
            a, c = os.path.join(t, "a.webm"), os.path.join(t, "b.webm")
            with open(a, "wb") as f:
                f.write(blob)
            subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-i", a, "-map", "0", "-c", "copy", "-metadata", f"title={mark}", c], check=True, capture_output=True, timeout=120)
            with open(c, "rb") as f:
                return f.read()
    except Exception:
        log.exception("Uslub belgisi yozilmadi")
        return blob


def signed_style(raw):
    """Botning o'zi yasagan stiker bo'lsa, uslubi. Aks holda None."""
    try:
        m = re.search(rb"SB1:(\d{1,2}|[fwjnm][0-7][vrg][0-9a-f]{30}[0-9][01](?:[0-8](?:[0-9a-z]{24})?)?);", gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    except Exception:
        return None
    s = m and m.group(1).decode()
    return s if s and (not s.isdigit() or int(s) < len(STYLES)) else None


def lettering_videos(text, style, kind, show=None):
    wrap = (lambda s: Show(s, *show)) if show else (lambda s: s)
    if show:
        text = text.upper() if style_of(style).get("move") == "fly" else text
        style = steady(style)
    if kind == "e":
        k = tiles_for(text)
        return make_videos(wrap(Lettering(text, style, 200 * k, 200, [text])), k)
    return make_videos(wrap(Lettering(text, style, 512)), 0)


def catalog(text, styles=None, names=None):
    """Foydalanuvchi yozuvi hamma uslubda, raqamlangan."""
    styles = styles or list(range(len(STYLES)))
    cw, ch, cols = 420, 230, 3
    rows = -(-len(styles) // cols)
    im = Image.new("RGB", (cols * cw, rows * ch), (24, 34, 58))
    d = ImageDraw.Draw(im)
    for i, st in enumerate(styles):
        s = style_of(st)
        x, y = i % cols * cw, i // cols * ch
        d.rounded_rectangle((x + 8, y + 8, x + cw - 8, y + ch - 8), 22, fill=(38, 52, 84))
        p = None
        if s.get("vec"):
            try:
                q = tgs_frames(vector_text(text, st, "s")[0], 30, 380)[0]
                q = ImageOps.contain(q.crop(q.getbbox()), (cw - 40, 160), Image.LANCZOS)
                p = Image.new("RGBA", (cw - 40, 160))
                p.paste(q, ((p.width - q.width) // 2, (p.height - q.height) // 2))
            except Exception:
                log.exception("Vektor namunasi chizilmadi")
        p = p or Lettering(text, st, cw - 40, 160).frame(0 if s.get("move") == "fly" else .3)
        im.paste(p, (x + 20, y + 56), p)
        d.rounded_rectangle((x + 18, y + 18, x + 66, y + 54), 12, fill=(255, 205, 60))
        d.text((x + 42, y + 36), str(i + 1), font=font("mont.ttf", 24), fill=(40, 25, 0), anchor="mm")
        d.text((x + 76, y + 36), names[i] if names else s["name"], font=font("mont.ttf", 20), fill=(215, 226, 248), anchor="lm")
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return b.getvalue()


# ================================================================ paydo bo'lish va ketish
# Yangilarini faqat oxiriga qo'shing: tartib raqami tugmalarda turadi
INS = [("⏹ Oddiy", "none"), ("🪂 Tepadan", "drop"), ("🚀 Pastdan otilib", "rocket"), ("➡️ Chapdan", "left"), ("⬅️ O'ngdan", "right"), ("🔍 Kattalashib", "pop"),
       ("🌀 Girdobdan", "spin"), ("🎴 Burilib", "flip"), ("✨ Yulduz changidan", "dust"), ("🧩 Bo'laklardan", "pieces"), ("🪄 Sehrli chiziq", "wand"), ("⭕ Doiradan", "iris"),
       ("🌊 To'lqindan", "wavy"), ("⚡ Chaqnab", "flash"), ("🍮 Jele", "jelly"), ("📺 Glitch", "glitch")]
OUTS = [("⏹ Oddiy", "none"), ("🚀 Raketa", "rocket"), ("🕳 Pastga tushib", "drop"), ("➡️ O'ngga", "right"), ("⬅️ Chapga", "left"), ("🔎 Kichrayib", "pop"),
        ("🌀 Girdobga", "spin"), ("🎴 Burilib", "flip"), ("💨 Changga aylanib", "dust"), ("💥 Portlab", "pieces"), ("🪄 Sehrli chiziq", "wand"), ("⭕ Doiraga", "iris"),
        ("🔥 Yonib", "burn"), ("🌫 Tutun bo'lib", "smoke"), ("🎈 Shardek uchib", "balloon"), ("📺 Ekran o'chib", "tv")]
GOLD = ("#ffffff", "#ffe27a", "#ffc53a")


def _back(v, s=1.9):
    return 1 + (s + 1) * (v - 1) ** 3 + s * (v - 1) ** 2


def _spring(v):
    return 1 - math.exp(-5.5 * v) * math.cos(10.5 * v) * (1 - v)


def _bounce(v):
    for a, b, c in ((1 / 2.75, 0, 0), (2 / 2.75, 1.5, .75), (2.5 / 2.75, 2.25, .9375), (9, 2.625, .984375)):
        if v < a:
            return 7.5625 * (v - b / 2.75) ** 2 + c


class Show:
    """Istalgan sahnaga paydo bo'lish va ketish qo'shadi. Birinchi kadr to'liq rasm: to'plamda ham shu ko'rinadi."""

    def __init__(self, scene, a, b):
        self.s, self.W, self.H, self.n = scene, scene.W, scene.H, 84
        self.a, self.b = INS[a][1], OUTS[b][1]
        self.r = random.Random(11)
        self.u = min(self.W, self.H)
        self.maps = {}

    def frame(self, t):
        sec, im = t * self.n / FPS, self.s.frame(t)
        o = .7 if self.b != "none" else .15
        e = .9 if self.a != "none" else .15
        s = .75
        if sec < s:
            return im
        if sec < s + o:
            return self.fx(im, self.b, 1 - (sec - s) / o, True)
        if sec < s + o + .1:
            return Image.new("RGBA", im.size)
        v = (sec - s - o - .1) / e
        return im if v >= 1 else self.fx(im, self.a, max(.02, v), False)

    def _map(self, kind):
        """0-255 xarita: qaysi joy oldin ko'rinadi."""
        if kind not in self.maps:
            W, H, r = self.W, self.H, random.Random(3)
            w, h = max(2, W * 40 // self.u), max(2, H * 40 // self.u)
            m = Image.new("L", (w, h))
            for y in range(h):
                for x in range(w):
                    g = (1 - y / h) if kind == "burn" else x / w
                    m.putpixel((x, y), int(255 * (.72 * g + .28 * r.random())))
            if kind == "burn":
                m = m.filter(ImageFilter.GaussianBlur(1.1))
            self.maps[kind] = (m, m.resize((W, H), Image.BICUBIC))
        return self.maps[kind]

    @staticmethod
    def _fade(im, k):
        if k < 1:
            im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, k))))
        return im

    def _masked(self, im, mask):
        im = im.copy()
        im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
        return im

    def _put(self, im, x=0.0, y=0.0, kx=1.0, ky=1.0, rot=0.0, op=1.0, foot=False):
        """Butun rasmni suradi, cho'zadi, buradi. foot: pastki cheti joyida qoladi."""
        W, H = self.W, self.H
        out = Image.new("RGBA", (W, H))
        if kx < .015 or ky < .015:
            return out
        if kx != 1 or ky != 1:
            im = im.resize((max(1, int(W * kx)), max(1, int(H * ky))), Image.BICUBIC)
        stamp(out, im, W / 2 + x, (H - H * ky / 2 if foot else H / 2) + y, rot, op)
        return out

    def _stars(self, out, v, n=9, where=None):
        for i in range(n):
            r = random.Random(i * 7 + 1)
            q = (v * 1.5 + r.random()) % 1
            x, y = where(r, q) if where else (self.W * r.uniform(.08, .92), self.H * r.uniform(.08, .92))
            stamp(out, sprite("star", self.u * r.uniform(.1, .2) * math.sin(math.pi * q), GOLD[i % 3]), x, y, 70 * q)

    def fx(self, im, kind, v, out):
        W, H, u, w = self.W, self.H, self.u, 1 - v
        f = (1 - w) if not out else 1 - w * w                # ketishda sekin boshlanib tezlashadi
        if kind == "none":
            return self._fade(im.copy(), v)
        if kind == "drop":
            if out:
                return self._put(im, y=H * 1.1 * w * w - H * .12 * math.sin(math.pi * min(1, w * 2.2)) * (w < .46), rot=-24 * w * w)
            b = _bounce(v)
            sq = .16 * max(0, 1 - abs(v - .4) * 12)
            return self._put(im, y=-H * 1.05 * (1 - b), kx=1 + sq, ky=1 - sq, foot=sq > 0)
        if kind == "rocket":
            if out:
                if w < .25:
                    q = math.sin(math.pi * w / .5)
                    return self._put(im, kx=1 + .1 * q, ky=1 - .16 * q, foot=True)
                q = (w - .25) / .75
                k, y = 1 + .25 * q, -H * 1.25 * q * q
                pic = self._put(im, y=y, kx=1 - .12 * q, ky=k)
            else:
                q, y = 1 - v, H * 1.1 * (1 - _back(v, 2.4))
                k = 1 + .2 * q
                pic = self._put(im, y=y, kx=1 - .1 * q, ky=k)
            res, r = Image.new("RGBA", (W, H)), random.Random(int(v * 40))
            if out or v < .5:
                for i in range(max(3, 3 * W // H)):
                    c = (i + .5) / max(3, 3 * W // H)
                    stamp(res, sprite("flame", u * r.uniform(.24, .34)).transpose(Image.FLIP_TOP_BOTTOM), W * (.3 + .4 * c if W == H else c), H * 1.03 + y + u * r.uniform(-.02, .08))
            res.alpha_composite(pic)
            return res
        if kind in ("left", "right"):
            d = -1 if kind == "left" else 1
            L = min(W, H * 2.5) * 1.1
            res = Image.new("RGBA", (W, H))
            for g, op in ((.16, .16), (.08, .3), (0, 1)):      # orqasida iz
                z = (1 - _back(max(0, v - g), 1.6)) if not out else max(0, w - g * .7) ** 2 * 1.1
                if g and abs(z) < .03:
                    continue
                res.alpha_composite(self._put(im, x=d * L * z, rot=(-d * 9 * z if W == H else 0), op=op if W == H or not out else op * min(1, v * 3)))
            return res if not W > H else self._fade(res, min(1, v * 4))
        if kind == "pop":
            if out:
                k = 1 + .14 * math.sin(math.pi * w / .6) if w < .3 else 1.14 * (1 - ((w - .3) / .7) ** 2)
                res = self._put(im, kx=k, ky=k)
            else:
                k = max(.02, _spring(v))
                k = min(1.14, k)
                res = self._put(im, kx=k, ky=k)
            return res
        if kind == "spin":
            k = _back(v, 1.2) if not out else 1 - w ** 1.6
            res = self._put(im, kx=k, ky=k, rot=(560 if W == H else 200) * (1 - f) * (1 if out else -1), op=min(1, v * 2.5))
            return res
        if kind == "flip":
            a = (1 - (1 - w) ** 2 if out else w * w) * math.pi * 1.5
            k = .55 + .45 * (1 - w)
            return self._put(im, kx=max(.03, abs(math.cos(a))) * k, ky=k, op=min(1, v * 4))
        if kind == "dust":
            m, big = self._map("dust")
            edge = v * 1.35 * 255                              # o'ngdan boshlab sochiladi, chapdan yig'iladi
            res = self._masked(im, big.point(lambda p: 255 if p < edge - 60 else 0))
            cw, ch = W / m.width, H / m.height
            small = im.resize((m.width, m.height), Image.BILINEAR)
            px, mp = small.load(), m.load()
            d, r = ImageDraw.Draw(res, "RGBA"), random.Random(5)
            for y in range(m.height):
                for x in range(m.width):
                    a, b = r.random(), r.random()
                    q = (mp[x, y] - edge + 60) / 90
                    c = px[x, y]
                    if not 0 <= q < 1 or c[3] < 60:
                        continue
                    X, Y = (x + .5) * cw + u * .34 * q * (.35 + a), (y + .5) * ch - u * .3 * q * q * (.2 + b) + u * .05 * math.sin(9 * q + 6 * a)
                    z = cw * .62 * (1 - q * .75)
                    c = (255, 232, 140) if a > .86 else c[:3]
                    d.ellipse((X - z, Y - z, X + z, Y + z), fill=c + (int(255 * (1 - q * q)),))
            self._stars(res, v, 5, lambda r, q: (W * min(.95, max(.05, v + r.uniform(-.1, .2))), H * r.uniform(.1, .9)))
            return res
        if kind == "pieces":
            res, r = Image.new("RGBA", (W, H)), random.Random(4)
            g = max(8, math.ceil(u / 6))
            cells = [(x, y) for y in range(0, H, g) for x in range(0, W, g)]
            for x, y in cells:
                a, b, c = r.random(), r.uniform(-1, 1), r.random()
                p = im.crop((x, y, min(W, x + g), min(H, y + g)))
                if not p.getbbox():
                    continue
                cx, cy = x + g / 2, y + g / 2
                if out:
                    q = w
                    dx, dy = (cx - W / 2) * (1.9 * q if W == H else .4 * q) * (.5 + a) + b * u * .45 * q, (cy - H / 2) * 1.6 * q * (.5 + c) - u * .28 * q + u * 1.0 * q * q
                    k, rot, op = 1 - .45 * q, 260 * b * q, min(1, v * 2.2)
                else:
                    q = min(1, max(0, (v * 1.5 - a * .5)))
                    q = (1 - q) ** 2.4
                    an = a * math.tau
                    dx, dy = math.cos(an) * u * .8 * q, math.sin(an) * u * .8 * q
                    k, rot, op = 1 - .4 * q, 220 * b * q, min(1, (1 - q) * 1.6)
                if q > .004:
                    if k < .99:
                        p = p.resize((max(1, int(p.width * k)), max(1, int(p.height * k))), Image.BILINEAR)
                    stamp(res, p, x + min(g, W - x) / 2 + dx, y + min(g, H - y) / 2 + dy, rot, op)
                else:
                    res.paste(p, (x, y))
            if out and w < .3:
                a = Image.new("L", (W, H))
                R = u * (.15 + 1.5 * w)
                ImageDraw.Draw(a).ellipse((W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R), fill=int(235 * (1 - w / .3)))
                fl = Image.new("RGBA", (W, H), (255, 236, 150, 0))
                fl.putalpha(a.filter(ImageFilter.GaussianBlur(u * .05)))
                res.alpha_composite(fl)
            return res
        if kind == "wand":
            x = (v if not out else w) * (W + u * .3) - u * .15
            m = Image.new("L", (W, H))
            sl = u * .14
            left = not out
            d = ImageDraw.Draw(m)
            d.polygon([(-9, -9), (x + sl, -9), (x - sl, H + 9), (-9, H + 9)] if left else [(x + sl, -9), (W + 9, -9), (W + 9, H + 9), (x - sl, H + 9)], fill=255)
            res = self._masked(im, m)
            line = Image.new("L", (W, H))
            ImageDraw.Draw(line).line((x + sl, 0, x - sl, H), fill=255, width=max(2, u // 34))
            fade = Image.new("L", (1, H))
            for y in range(H):
                fade.putpixel((0, y), int(255 * math.sin(math.pi * (y + .5) / H) ** .6))
            line = ImageChops.multiply(line, fade.resize((W, H)))
            for c, k, g in (((255, 200, 60), .05, 2.2), ((255, 255, 235), .006, 1.3)):
                lay = Image.new("RGBA", (W, H), c + (0,))
                lay.putalpha(line.filter(ImageFilter.GaussianBlur(u * k)).point(lambda p, g=g: min(255, int(p * g))))
                res.alpha_composite(lay)
            self._stars(res, v, 8, lambda r, q: (x - (1 if left else -1) * u * (.03 + .3 * q) * r.random() + u * r.uniform(-.06, .06), H * r.uniform(.05, .95)))
            return res
        if kind == "iris":
            R = math.hypot(W, H) / 2 * (_back(v, .8) if not out else v ** 1.3)
            m = Image.new("L", (W, H))
            bx = (W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R)
            ImageDraw.Draw(m).ellipse(bx, fill=255)
            res = self._masked(im, m.filter(ImageFilter.GaussianBlur(u * .006)))
            if 2 < R < math.hypot(W, H) / 2 * .97:
                ring = Image.new("L", (W, H))
                ImageDraw.Draw(ring).ellipse(bx, outline=255, width=max(2, u // 28))
                near = self.s.frame(0).getchannel("A").filter(ImageFilter.GaussianBlur(u * .03)).point(lambda p: min(255, p * 3))
                for c, k, g in (((255, 190, 50), .025, 1.6), ((255, 255, 230), .004, 1)):
                    lay = Image.new("RGBA", (W, H), c + (0,))
                    lay.putalpha(ImageChops.multiply(near, ring.filter(ImageFilter.GaussianBlur(u * k)).point(lambda p, g=g: min(255, int(p * g)))))
                    res.alpha_composite(lay)
            return res
        if kind == "wavy":
            res, h = Image.new("RGBA", (W, H)), max(1, H // 64)
            for y in range(0, H, h):
                dx = u * .3 * w ** 1.5 * math.sin(y / H * 11 + v * 12)
                res.paste(im.crop((0, y, W, min(H, y + h))), (int(dx), y))
            return self._fade(res, min(1, v * 1.8))
        if kind == "flash":
            a = im.getchannel("A")
            res = Image.new("RGBA", (W, H))
            k = min(1, .25 + .75 * _back(min(1, v / .35), 1))
            p = min(1, v / .25) * (1 if v < .4 else 1 - (v - .4) / .6)
            glow = Image.new("RGBA", (W, H), (255, 214, 90, 0))
            glow.putalpha(a.filter(ImageFilter.GaussianBlur(u * .05)).point(lambda q: min(255, int(q * 1.7 * p))))
            res.alpha_composite(glow)
            if v > .3:
                res.alpha_composite(im)
            white = Image.new("RGBA", (W, H), (255, 255, 250, 0))
            white.putalpha(a.point(lambda q: int(q * p)))
            res.alpha_composite(white)
            if v < .75:
                self._stars(res, v, 8)
            return res if k > .995 else self._put(res, kx=k, ky=k)
        if kind == "jelly":
            k = max(.03, _spring(min(1, v * 1.05)))
            return self._put(im, kx=max(.3, min(1.12, 2 - k)) if k > .6 else .5 + .6 * k, ky=min(1.1, k), foot=True)
        if kind == "glitch":
            r = random.Random(int(v * 13))
            d = int(u * .09 * w * r.choice((-1, 1)))
            ch = im.split()
            sh = [ImageChops.offset(c, d * s, 0) for c, s in ((ch[0], 1), (ch[1], 0), (ch[2], -1))]
            al = [ImageChops.offset(ch[3], d * s, 0) for s in (1, 0, -1)]
            sh = [ImageChops.multiply(c, a) for c, a in zip(sh, al)]
            res = Image.merge("RGBA", (*sh, ImageChops.lighter(ImageChops.lighter(al[0], al[1]), al[2])))
            res = Image.blend(res, im, v ** 3)
            for _ in range(int(7 * w) + 1):
                y, h = r.randrange(H), r.randint(H // 24 + 1, H // 7 + 1)
                box = (0, y, W, min(H, y + h))
                p = res.crop(box)
                res.paste((0, 0, 0, 0), box)
                res.paste(p, (int(u * .28 * w * r.uniform(-1, 1)), y))
            return self._fade(res, 1 if v > .55 else r.choice((.25, .7, 1)))
        if kind == "burn":
            m, big = self._map("burn")
            edge = int(v * 1.25 * 255) - 30
            res = self._masked(im, big.point(lambda p: 255 if p < edge else 0))
            a = im.getchannel("A")
            for c, lo, hi in (((60, 20, 6), -20, 3), ((255, 92, 12), -9, 6), ((255, 226, 110), -1, 6)):
                lay = Image.new("RGBA", (W, H), c + (0,))
                lay.putalpha(ImageChops.multiply(a, big.point(lambda p, lo=lo, hi=hi: 255 if edge + lo < p < edge + hi else 0).filter(ImageFilter.GaussianBlur(u * .005))))
                res.alpha_composite(lay)
            r, n = random.Random(int(v * 30)), max(7, 7 * W // H)
            line = min(H - 1, int(H * (1 - min(1, max(0, (edge / 255 - .14) / .72)))))      # yonayotgan chiziq: pastdan tepaga emas, tepadan pastga
            for i in range(n):
                x = W * (i + .5) / n + u * r.uniform(-.03, .03)
                if v > .06 and a.getpixel((min(W - 1, max(0, int(x))), line)) > 90:
                    stamp(res, sprite("flame", u * r.uniform(.16, .28)), x, line - u * .05)
            for i in range(10):
                q = (w * 2 + r.random()) % 1
                stamp(res, sprite("dot", u * .025, "#ffb13a"), W * r.uniform(.15, .85), line - u * .4 * q, 0, 1 - q)
            return res
        if kind == "smoke":
            b = im.filter(ImageFilter.GaussianBlur(u * .09 * w)) if w > .05 else im
            k = 1 - .2 * w
            g = Image.merge("RGBA", (*[c.point(lambda p: int(p + (225 - p) * w * .8)) for c in b.split()[:3]], b.getchannel("A")))
            if w > .05:                                      # chetlari tekis kesilib qolmasin
                c, m = int(u * .16), Image.new("L", (W, H))
                ImageDraw.Draw(m).rounded_rectangle((c, c, W - c, H - c), int(u * .3), fill=255)
                m = m.filter(ImageFilter.GaussianBlur(u * .07))
                g = self._masked(g, m.point(lambda p: int(255 - (255 - p) * min(1, w * 2))))
            return self._put(g, y=-H * .2 * w * w, kx=k, ky=k, rot=6 * w if W == H else 0, op=min(1, v * 1.5))
        if kind == "balloon":
            return self._put(im, x=u * .1 * math.sin(w * 8), y=-H * 1.15 * w ** 1.7, kx=1 - .25 * w, ky=1 - .25 * w, rot=(10 if W == H else 1.5) * math.sin(w * 8 + 1))
        if kind == "tv":
            q = im.copy()
            a = q.getchannel("A")
            lit = Image.new("RGBA", (W, H), (235, 250, 255, 0))
            lit.putalpha(a.point(lambda p: int(p * min(1, w * 1.5))))
            q.alpha_composite(lit)
            if w < .5:
                return self._put(q, kx=1 + .08 * w, ky=max(.03, 1 - (w / .5) ** .7))
            return self._put(q, kx=max(.02, 1.04 * (1 - (w - .5) / .5) ** 1.5), ky=.03)
        return im


def letter_pose(kind, v, k, cap, H, out, r):
    """Vektor harfning holati: (dx, dy, x%, y%, burilish, ko'rinish). v: 0 yo'q, 1 joyida."""
    w = 1 - v
    g = w * w
    fade = min(1, v * 3)
    b = 1 - _back(v, 2.2)
    if kind == "drop":
        return (0, H * .8 * g, 1, 1, 50 * g * r, fade) if out else (0, -H * .8 * (1 - _bounce(v)), 1, 1, 0, fade)
    if kind == "rocket":
        return (0, -H * .9 * g + cap * .2 * math.sin(math.pi * min(1, w * 3)) * (w < .34), 1 - .2 * w, 1 + .35 * w, 0, fade) if out else (0, H * .8 * b, 1, 1 + .2 * w, 0, fade)
    if kind in ("left", "right"):
        d = -1 if kind == "left" else 1
        return d * cap * 2.6 * (g if out else b), 0, 1, 1, d * 25 * (g if out else b), fade
    if kind in ("pop", "iris"):
        s = max(0, 1 - g if out else _spring(v))
        return 0, 0, s, s, 0, 1
    if kind == "spin":
        s = max(0, 1 - g if out else _back(v, 1.4))
        return 0, 0, s, s, 360 * (g if out else -g), 1
    if kind == "flip":
        return 0, 0, math.cos(math.pi * 1.5 * (w if out else g)) * (.6 + .4 * v), .6 + .4 * v, 0, fade
    if kind in ("dust", "pieces"):
        a = r * 9
        R = cap * (1.5 if kind == "pieces" else .9) * (w if out else g)
        return math.cos(a) * R + (R * .5 if kind == "dust" else 0), math.sin(a) * R + (cap * 1.1 * g if out and kind == "pieces" else 0), 1 - .7 * w, 1 - .7 * w, 220 * r * (w if out else g), fade
    if kind == "wavy":
        return cap * .25 * math.sin(v * 12) * w, cap * .9 * w * math.cos(v * 9), 1, 1, 12 * math.sin(v * 12) * w, fade
    if kind == "flash":
        return 0, 0, 1 + 1.1 * g, 1 + 1.1 * g, 0, v
    if kind == "jelly":
        s = _spring(v)
        return 0, cap * .5 * (1 - s), max(.2, 2 - s) if s > .6 else .5 + s, s, 0, fade
    if kind == "glitch":
        j = math.sin(int(v * 9) * 7.3 + r * 5)
        return cap * .5 * j * w, cap * .12 * j * w, 1, 1, 0, 1 if v > .6 else .35 + .65 * (j > 0)
    if kind == "burn":
        return cap * .1 * math.sin(w * 20), -cap * .5 * w, 1 - .5 * w, 1 - .2 * w, 0, v
    if kind == "smoke":
        return cap * .25 * math.sin(w * 5 + r), -cap * .9 * w, 1 + .5 * w, 1 + .5 * w, 15 * r * w, v ** 1.5
    if kind == "balloon":
        return cap * .25 * math.sin(w * 7 + r * 3), -H * .85 * w ** 1.7, 1, 1, 14 * math.sin(w * 7), fade
    if kind == "tv":
        return 0, 0, (1 + .2 * w if w < .6 else 1.12 * (1 - (w - .6) / .4)), max(.04, 1 - w / .6), 0, 1
    return 0, 0, 1, 1, 0, v                                  # none, wand: harfma-harf


def letter_show(x, y, k, cap, H, show, r):
    """Harf qatlami uchun kalit kadrlar: turadi, ketadi, qaytadan paydo bo'ladi. (joy, kattalik, ko'rinish, burilish, surilish)."""
    a, b = INS[show[0]][1], OUTS[show[1]][1]
    lin = {"i": {"x": 1, "y": 1}, "o": {"x": 0, "y": 0}}
    pts = [(0, (0, 0, 1, 1, 0, 1))]
    t0, d = 44 + int(16 * k), 26 if b != "none" else 6
    t1, e = 92 + int(26 * k), 36 if a != "none" else 6
    pts += [(t0 + d * i // 9, letter_pose(b, 1 - i / 9, k, cap, H, True, r)) for i in range(9)]
    pts += [(t0 + d, (0, 0, .01, .01, 0, 0)), (t1, (0, 0, .01, .01, 0, 0))]
    pts += [(t1 + 1 + e * i // 13, letter_pose(a, i / 13, k, cap, H, False, r)) for i in range(1, 13)]
    pts.append((t1 + 1 + e, (0, 0, 1, 1, 0, 1)))
    clean_, last = [], -1
    for t, p in pts:
        if t > last:
            clean_.append((t, p))
            last = t
    one = _one(lin)
    pos = [_key(t, [round(x + p[0], 1), round(y + p[1], 1), 0], lin) for t, p in clean_] + [_end([round(x, 1), round(y, 1), 0])]
    sc = [_key(t, [round(p[2] * 100), round(p[3] * 100), 100], lin) for t, p in clean_] + [_end([100, 100, 100])]
    op = [_key(t, [round(100 * max(0, min(1, p[5])))], one) for t, p in clean_] + [_end([100])]
    rot = [_key(t, [round(p[4])], one) for t, p in clean_] + [_end([0])]
    return pos, sc, op, rot if any(p[4] for _, p in clean_) else None, [p[0] for _, p in clean_]


_demo, _demo_lock = {}, threading.Lock()


def show_demo(which):
    """Hamma harakatlar bitta jonli rasmda (MP4). Bir marta chiziladi."""
    with _demo_lock:
        if which in _demo:
            return _demo[which]
        names, c, lab, cols, fps = (INS, OUTS)[which], 132, 26, 4, 15
        ids = list(range(1, len(names))) 
        rows = -(-len(ids) // cols)
        W, H = cols * c, rows * (c + lab)
        bg = Image.new("RGB", (W, H), (24, 34, 58))
        d = ImageDraw.Draw(bg)
        for k, i in enumerate(ids):
            x, y = k % cols * c, k // cols * (c + lab)
            d.rounded_rectangle((x + 3, y + 3, x + c - 3, y + c + lab - 3), 14, fill=(44, 62, 96))
            d.text((x + c / 2, y + c + 8), names[i][0].split(" ", 1)[1], font=font("mont.ttf", 13), fill=(255, 205, 60), anchor="mm")

        class Pic:
            W = H = 112

            def frame(self, t):
                return pic.copy()
        pic = Image.new("RGBA", (112, 112))
        stamp(pic, sprite("heart" if which == 0 else "crown", 84, "#ff3d78"), 56, 56)
        shows = [Show(Pic(), 0 if which else i, i if which else 0) for i in ids]
        with tempfile.TemporaryDirectory() as tmp:
            src, out = os.path.join(tmp, "a.raw"), os.path.join(tmp, "a.mp4")
            with open(src, "wb") as f:
                for i in range(30):
                    sec, im = i / fps, bg.copy()
                    for k, s in enumerate(shows):
                        if which:
                            v = 1 if sec < .5 else 1 - (sec - .5) / .9
                            v = v if sec < 1.4 else 0
                        else:
                            v = 0 if sec < .15 else min(1, (sec - .15) / 1.0)
                        if v > .01:
                            p = pic if v >= 1 else s.fx(pic.copy(), names[ids[k]][1], v, bool(which))
                            im.paste(p, (k % cols * c + 10, k // cols * (c + lab) + 8), p)
                    f.write(im.tobytes())
            subprocess.run([ffmpeg_path(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", src, "-an", "-c:v", "libx264",
                            "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-threads", "1", "-movflags", "+faststart", out], check=True, capture_output=True, timeout=300)
            with open(out, "rb") as f:
                _demo[which] = f.read()
        return _demo[which]


def steady(style):
    """Paydo bo'lish alohida tanlansa, uslubning o'zidagi uchib kelish o'chadi."""
    s = dict(style_of(style))
    if s.get("move") == "fly":
        s["move"] = "wave"
    return s


# ================================================================ Telegram
KW = dict(read_timeout=120, write_timeout=120, connect_timeout=30, pool_timeout=60)
HELLO = ("Salom! 👋 Men yozuvingizdan harakatlanadigan 💎 Premium emoji va 🎟 stiker yasayman.\n\n"
         "✍️ Ismingiz yoki istalgan so'zni yozing. Masalan: Yanvar\n"
         "🖼 Yoki rasm yuboring: kichik ikonka, bo'laklardan katta rasm yoki harakatli stiker qilaman.\n"
         "🎬 Yoki 3–5 soniyalik video yuboring, undan stiker yasayman.\n"
         "🎨 Yoqqan tayyor stiker yoki Premium emojini yuboring, ism yoki rasmingizni o'shaning uslubida yasayman.")


def ready_zip(raw):
    """Zipdan (nomi, emojisi, emoji videolari, stiker videolari). nom.txt: 1-qator nomi, 2-qator emojisi."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    title, emo, emojis, stickers = "Animatsiyalar", "✨", [], []
    files = [i for i in z.infolist() if not i.is_dir() and not i.filename.startswith("__MACOSX")]
    order = lambda i: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", i.filename.lower())]
    for i in sorted(files, key=order):
        name = i.filename.lower()
        if name.endswith("nom.txt") and i.file_size < 500:
            lines = z.read(i).decode("utf-8", "replace").split("\n")
            title = lines[0].strip()[:60] or title
            emo = (lines[1].strip() if len(lines) > 1 else "") or emo
        elif name.endswith(".tgs"):
            if i.file_size > 64 * 1024:
                raise ValueError(f"{i.filename} juda katta, 64 KB dan oshmasin.")
            (stickers if "stiker" in name else emojis).append(z.read(i))
        elif name.endswith(".webm"):
            if i.file_size > 256 * 1024:
                raise ValueError(f"{i.filename} juda katta, 256 KB dan oshmasin.")
            blob = z.read(i)
            small = b"\xb0\x81\x64" in blob[:1500] and b"\xba\x81\x64" in blob[:1500]      # 100x100
            if small and len(blob) > 64 * 1024:
                raise ValueError(f"{i.filename} juda katta, emoji 64 KB dan oshmasin.")
            (emojis if small else stickers).append(blob)
    if not emojis and not stickers:
        raise ValueError("Zip ichida .tgs yoki .webm animatsiya topilmadi.")
    if len(emojis) > 120 or len(stickers) > 50:
        raise ValueError("Zipda animatsiya juda ko'p.")
    return title, emo, emojis, stickers


def warm():
    try:
        fonttools()
        lottie()
        show_demo(0)
        show_demo(1)
    except Exception:
        log.exception("TGS kutubxonasi o'rnatilmadi, emojilarning rasmchasi ishlatiladi")


NO_BG = ("Yozuvni fonidan ajrata olmadim 😕\nNamunada yozuvning o'zi yirik, orqa foni esa bir xil rangda bo'lsin. "
         "Videoni yozuv atrofidan qirqib yuborsangiz yaxshi bo'ladi.")


def main():
    from telegram import BotCommand, InlineKeyboardButton as B, InlineKeyboardMarkup as KB, InputSticker, MessageEntity, Update
    from telegram.constants import StickerFormat, StickerType
    from telegram.error import BadRequest, RetryAfter
    from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

    lock = asyncio.Lock()
    PACKS = {"e": ("emoji", "Emojilarim", 200, StickerType.CUSTOM_EMOJI), "s": ("stiker", "Stikerlarim", 120, StickerType.REGULAR)}

    class PackFull(Exception):
        pass

    def style_kb(mine, tpl=()):
        b = [B(f"{i + 1} {s['emo']}", callback_data=f"s:{i}") for i, s in enumerate(STYLES)]
        b += [B(f"{len(STYLES) + i + 1} 🎨", callback_data=f"z:{c}") for i, c in enumerate(mine)]
        b += [B(f"📄 {i + 1}-shablon", callback_data=f"t:{i}") for i in range(len(tpl))]
        return KB([b[i:i + 5] for i in range(0, len(b), 5)] + [[B(f"🎁 Hammasi, {len(STYLES)} xil uslubda", callback_data="s:all")]])

    def kind_kb(back):
        return KB([[B("💎 Premium emoji", callback_data="k:e"), B("🎟 Stiker", callback_data="k:s")], [B("⬅️ Orqaga", callback_data=back)]])

    async def start(update, context):
        for k in ("text", "photo", "clip", "style", "next", "title_for"):
            context.user_data.pop(k, None)
        await context.bot.send_message(update.effective_chat.id, HELLO, reply_markup=KB([[B("🎨 O'zim uslub yarataman", callback_data="u:new")]]))

    async def on_create(update, context):
        """Uslubni noldan yaratish: rang, chegara, keyin harakat, bezak va shrift."""
        chat_id, q = update.effective_chat.id, update.callback_query
        if q:
            await q.answer()
        step = q.data.split(":") if q else ["u", "new"]
        if step[1] == "new":
            b = [B(f[0], callback_data=f"u:f:{i}") for i, f in enumerate(FILLS)]
            await context.bot.send_message(chat_id, "🎨 Yangi uslub, 1-qadam. Harflar qaysi rangda bo'lsin?", reply_markup=KB([b[i:i + 3] for i in range(0, len(b), 3)]))
        elif step[1] == "f":
            b = [B(l[0], callback_data=f"u:l:{int(step[2])}:{i}") for i, l in enumerate(LINES)]
            await context.bot.send_message(chat_id, f"Harflar: {FILLS[int(step[2])][0]}\n\n2-qadam. Chegarasi qaysi rangda bo'lsin?",
                                           reply_markup=KB([b[i:i + 2] for i in range(0, len(b), 2)] + [[B("⬅️ Orqaga", callback_data="u:new")]]))
        else:
            f, l = FILLS[int(step[2])], LINES[int(step[3])]
            await preview(context, chat_id, f"w0{f[1]}{f[2]}{f[3]}{f[4]}{l[1]}ffffff{l[2]}00")

    # O'rganilgan uslublar qadab qo'yilgan xabarda turadi: Render qayta yonsa ham yo'qolmaydi
    async def my_styles(context, chat_id):
        ud = context.user_data
        if ud.get("mine") is None:
            ud["mine"], ud["tpl"], ud["mine_msg"] = [], [], None
            try:
                m = (await context.bot.get_chat(chat_id)).pinned_message
                if m and m.text and m.text.startswith("🎨 Mening uslublarim"):
                    ud["mine"] = re.findall(r"\b[fwjnm][0-7][vrg][0-9a-f]{30}[0-9][01](?:[0-8](?:[0-9a-z]{24})?)?\b", m.text)
                    ud["tpl"] = re.findall(r"^T[0-7]:\S+$", m.text, re.M)
                    ud["mine_msg"] = m.message_id
            except Exception:
                log.exception("Uslublar o'qilmadi")
        return ud["mine"]

    async def save_style(context, chat_id, code):
        mine = await my_styles(context, chat_id)
        tpl = context.user_data["tpl"]
        if code.startswith("T"):
            tpl[:] = [c for c in tpl if c[3:] != code[3:]] + [code]
            del tpl[:-5]
        elif code not in mine:
            mine.append(code)
            del mine[:-6]
        text = "🎨 Mening uslublarim (bu xabarni o'chirmang)\n" + "\n".join(mine + tpl)
        try:
            if context.user_data.get("mine_msg"):
                await context.bot.edit_message_text(text, chat_id=chat_id, message_id=context.user_data["mine_msg"])
                return
        except BadRequest as e:
            if "not modified" in str(e).lower():
                return
        try:
            m = await context.bot.send_message(chat_id, text)
            context.user_data["mine_msg"] = m.message_id
            await context.bot.pin_chat_message(chat_id, m.message_id, disable_notification=True)
        except Exception:
            log.exception("Uslub qadab qo'yilmadi")

    async def preview(context, chat_id, code):
        word = context.user_data.get("text") or "Namuna"
        codes = [code[0] + str(i) + code[2:] for i in range(len(FONTS))]
        pic = await asyncio.to_thread(catalog, word, codes, [f"{i + 1}-shrift" for i in range(len(FONTS))])
        b = [B(f"{i + 1}-shrift", callback_data="a:" + c) for i, c in enumerate(codes)]
        mv = [B(("✅ " if k == code[0] else "") + v, callback_data="p:" + k + code[1:]) for k, v in MOVES.items() if k != "m" or len(code) > 36]
        now = int(code[35:36] or 0)
        de = [B(("✅" if k == now else "") + e, callback_data="p:" + code[:35] + str(k) + code[36:]) for k, (_, e) in enumerate(DECOR)]
        await context.bot.send_photo(chat_id, pic, caption=f"Uslub tayyor! 🎨\nHarakati: {MOVES[code[0]]}\nBezagi: {DECOR[now][1]}\n\n"
                                     "1️⃣ Harakati yoki bezagini almashtirsa bo'ladi (pastdagi tugmalar)\n2️⃣ So'ng yoqqan shriftni tanlang, uslub saqlanadi 👇",
                                     reply_markup=KB([b[:4], b[4:], mv[:2], mv[2:4], *([mv[4:]] if mv[4:] else []), de[:4], de[4:]]), **KW)

    async def study(context, chat_id, file_ids, spare=None, emoji=None):
        await context.bot.send_message(chat_id, "Namunani o'rganyapman... 🔎")

        async def load(ids):
            return [bytes(await (await context.bot.get_file(i, **KW)).download_as_bytearray(**KW)) for i in ids]
        try:
            raw = await load(file_ids)
            own = signed_style(raw[0])
            if own:                                          # botning o'z stikeri: uslub aynan o'sha
                ud = context.user_data
                ud["next"] = ud["style"] = own
                name = style_of(own)["name"]
                if ud.get("text"):
                    await context.bot.send_message(chat_id, f"Bu o'zim yasagan stiker ({name}) ✅ «{ud['text']}» ni aynan shu uslubda yasayman. Nima bo'lsin?", reply_markup=kind_kb("again"))
                else:
                    await context.bot.send_message(chat_id, f"Bu o'zim yasagan stiker ({name}) ✅ Endi ism yozing ✍️ Aynan shu ko'rinish va animatsiyada yasayman.")
                return
            async with lock:
                try:
                    code = await asyncio.to_thread(learn, raw)
                except Exception:
                    if not spare:
                        raise
                    log.exception("Asl fayl ochilmadi, rasmchasidan olamiz")
                    code = await asyncio.to_thread(learn, await load(spare))
            code, path = code.split("|")
            await preview(context, chat_id, code + guess_decor(emoji, code) + path)
        except ValueError:
            await context.bot.send_message(chat_id, NO_BG)
        except Exception:
            log.exception("Namunani o'rganishda xato")
            await context.bot.send_message(chat_id, "Bu namunani o'qiy olmadim 😕 Boshqasini yuborib ko'ring.")

    async def on_learn(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        f = ud.get("clip") or ud.get("photo")
        if f:
            await study(context, q.message.chat_id, [f])
        else:
            await context.bot.send_message(q.message.chat_id, HELLO)

    async def on_move(update, context):
        await update.callback_query.answer()
        await preview(context, update.callback_query.message.chat_id, update.callback_query.data[2:])

    async def on_accept(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer("Saqlandi ✅")
        chat_id, code = q.message.chat_id, q.data[2:]
        await save_style(context, chat_id, code)
        ud.update(photo=None, clip=None, next=code)
        if ud.get("text"):
            ud["style"] = code
            await context.bot.send_message(chat_id, f"Uslub saqlandi! ✅ «{ud['text']}» dan nima yasaymiz?", reply_markup=kind_kb("again"))
        else:
            await context.bot.send_message(chat_id, "Uslub saqlandi! ✅ Endi ism yozing ✍️ yoki rasm yuboring 🖼 Hammasini shu uslubda yasayman.")

    def good_word(text):
        text = clean(text or "")
        return text if text.strip(" .,-'\"") and len(text) <= MAX_LEN and not bad_chars(text) else None

    async def from_stickers(context, chat_id, stickers, word=None):
        """Tayyor stiker yoki Premium emojilardan uslub oladi."""
        context.user_data.update(text=word, photo=None, clip=None, style=None, next=None)
        thumbs = [st.thumbnail.file_id for st in stickers if st.thumbnail]
        await study(context, chat_id, [st.file_id for st in stickers], thumbs if len(thumbs) == len(stickers) else None, stickers[0].emoji)

    async def on_template(update, context):
        """Usta bergan shablon fayli (.TGS yoki .json, «Fayl» qilib yuborilgan)."""
        f, chat_id, ud = update.message.document, update.effective_chat.id, context.user_data
        if (f.file_name or "").lower().endswith(".zip"):
            if (f.file_size or 0) > 15_000_000:
                await context.bot.send_message(chat_id, "📦 Zip juda katta (15 MB dan oshmasin).")
                return
            try:
                raw = bytes(await (await context.bot.get_file(f.file_id, **KW)).download_as_bytearray(**KW))
            except Exception:
                log.exception("Zip yuklanmadi")
                await context.bot.send_message(chat_id, "📦 Zipni yuklab ololmadim. Qayta yuboring.")
                return
            await on_ready_zip(context, chat_id, update.effective_user.id, raw)
            return
        if not (f.file_name or "").lower().endswith((".tgs", ".json")) or (f.file_size or 0) > 3_000_000:
            await context.bot.send_message(chat_id, HELLO)
            return
        try:
            raw = bytes(await (await context.bot.get_file(f.file_id, **KW)).download_as_bytearray(**KW))
            await asyncio.to_thread(template_fill, raw, "Namuna", FONTS[0])
        except TemplateError as e:
            await context.bot.send_message(chat_id, f"📄 {e}")
            return
        except Exception:
            log.exception("Shablonda xato")
            await context.bot.send_message(chat_id, "Shablonni o'qiy olmadim 😕")
            return
        ud["tpl_new"] = f.file_id
        pic = await asyncio.to_thread(catalog, "Namuna", [f"w{i}vffd23cffd23cffd23c2a1a66ffffff2070"[:36] for i in range(len(FONTS))], [f"{i + 1}-shrift" for i in range(len(FONTS))])
        b = [B(f"{i + 1}-shrift", callback_data=f"tf:{i}") for i in range(len(FONTS))]
        await context.bot.send_photo(chat_id, pic, caption="Shablon to'g'ri! 📄 Ismlar qaysi shriftda yozilsin? 👇", reply_markup=KB([b[:4], b[4:]]), **KW)

    async def on_template_font(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        chat_id = q.message.chat_id
        if not ud.get("tpl_new"):
            await context.bot.send_message(chat_id, "Shablon faylini qayta yuboring 📄")
            return
        code = f"T{q.data[3:]}:{ud['tpl_new']}"
        await save_style(context, chat_id, code)
        ud.update(text=None, photo=None, clip=None, style=None, next=code)
        await context.bot.send_message(chat_id, "Shablon saqlandi! ✅ Endi ismlarni birma-bir yozing ✍️")

    async def on_template_pick(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        await my_styles(context, q.message.chat_id)
        i = int(q.data[2:])
        if i >= len(ud["tpl"]) or not ud.get("text"):
            await context.bot.send_message(q.message.chat_id, HELLO)
            return
        ud["style"] = ud["next"] = ud["tpl"][i]
        await context.bot.send_message(q.message.chat_id, f"«{ud['text']}» shablonda. Nima yasaymiz?", reply_markup=kind_kb("again"))

    async def on_sticker(update, context):
        await from_stickers(context, update.effective_chat.id, [update.message.sticker])

    async def show_styles(context, chat_id, text):
        mine = await my_styles(context, chat_id)
        pic = await asyncio.to_thread(catalog, text, list(range(len(STYLES))) + mine)
        await context.bot.send_photo(chat_id, pic, caption=f"«{text}» uchun uslub tanlang 👇", reply_markup=style_kb(mine, context.user_data["tpl"]), **KW)

    async def on_text(update, context):
        chat_id, text = update.effective_chat.id, clean(update.message.text or "")
        ents = [e for e in (update.message.entities or []) if e.custom_emoji_id]
        if ents:                                             # Premium emoji: namuna, yonidagi so'z: yangi yozuv
            ids = [e.custom_emoji_id for e in ents][:8]
            got = {st.custom_emoji_id: st for st in await context.bot.get_custom_emoji_stickers(list(dict.fromkeys(ids)))}
            stickers = [got[i] for i in ids if i in got]
            if stickers:
                u = (update.message.text or "").encode("utf-16-le")
                for e in sorted(ents, key=lambda e: -e.offset):
                    u = u[:e.offset * 2] + u[(e.offset + e.length) * 2:]
                await from_stickers(context, chat_id, stickers, good_word(u.decode("utf-16-le")))
                return
        rep = update.message.reply_to_message
        if rep and rep.sticker and good_word(text):          # stikerga javoban so'z yozilsa
            await from_stickers(context, chat_id, [rep.sticker], good_word(text))
            return
        kind = context.user_data.pop("title_for", None)
        if kind:                                             # yangi to'plamning nomi
            title = " ".join((update.message.text or "").split())[:60]
            await make(context, chat_id, update.effective_user.id, kind, {"pack": None, "title": title})
            return
        bad = bad_chars(text)
        if bad or not text.strip(" .,-'\""):
            await context.bot.send_message(chat_id, "Faqat harf, raqam va oddiy belgilar bo'lsin (emojisiz) ✍️")
            return
        if len(text) > MAX_LEN:
            await context.bot.send_message(chat_id, f"Biroz uzun ekan. {MAX_LEN} belgigacha yozing ✍️")
            return
        code = context.user_data.get("next")
        context.user_data.update(text=text, photo=None, clip=None, style=code)
        if code:
            await context.bot.send_message(chat_id, f"«{text}» dan nima yasaymiz?", reply_markup=kind_kb("again"))
            return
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
        code = context.user_data.get("next")
        context.user_data.update(photo=f.file_id, text=None, clip=None, style=None, cut=None)
        mine = await my_styles(context, chat_id)
        rows = [[B("🔹 Kichik ikonka emoji", callback_data="g:1")], [B("🧩 Bo'laklardan katta rasm", callback_data="g:0")], [B("🎟 Stiker", callback_data=f"g:{STICKER}")]]
        if code and not code.startswith("T"):
            rows.append([B("🎨 Tanlangan uslubda, ramkali", callback_data="pn")])
        rows += [[B(f"🎨 {i + 1}-uslubim", callback_data=f"z:{c}") for i, c in enumerate(mine)][k:k + 3] for k in range(0, len(mine), 3)]
        rows.append([B("🔎 Yozuv uslubini o'rganish", callback_data="learn")])
        await context.bot.send_message(chat_id, "Zo'r rasm! Nima qilamiz? 👇\n\n🔹 Kichik ikonka: bitta tiniq Premium emoji\n🧩 Katta rasm: 4–25 ta emojidan yig'iladi\n"
                                                "🎟 Stiker: katta, hammada ishlaydi\n\nHar birida fonini olib tashlash va 18 xil effekt bor.", reply_markup=KB(rows))

    async def ask_cut(context, chat_id):
        """Uslubli ramkadan oldin: fonsiz, doira yoki to'liq."""
        ud, bot = context.user_data, context.bot
        await bot.send_message(chat_id, "Ko'rinishlarini tayyorlayapman... 🔎")
        try:
            raw = bytes(await (await bot.get_file(ud["photo"], **KW)).download_as_bytearray(**KW))
            async with lock:
                pic, ok = await asyncio.to_thread(picture_preview, raw, 1)
            await bot.send_photo(chat_id, pic, caption="Ramka ichida qaysi ko'rinishi tursin? 👇", reply_markup=KB([[B(CUTS[k], callback_data=f"w:{k}") for k in ok]]), **KW)
        except Exception:
            log.exception("Rasm ko'rinishida xato")
            await bot.send_message(chat_id, "Nima yasaymiz?", reply_markup=kind_kb("new"))

    async def on_next_style(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        if ud.get("photo") and ud.get("next"):
            ud["style"] = "S:" + ud["next"]
            await ask_cut(context, q.message.chat_id)
        else:
            await context.bot.send_message(q.message.chat_id, HELLO)

    async def on_grid(update, context):
        """Rasmdan emoji: kattaligi, ko'rinishi, harakati."""
        q, ud, bot = update.callback_query, context.user_data, context.bot
        await q.answer()
        chat_id, step = q.message.chat_id, q.data.split(":")
        if not ud.get("photo"):
            await bot.send_message(chat_id, HELLO)
            return
        if step[0] == "g" and step[1] == "0":
            b = [B(f"{n}×{n} ({n * n} ta)", callback_data=f"g:{n}") for n in (2, 3, 4, 5)]
            await bot.send_message(chat_id, "🧩 Nechta bo'lakdan yig'ilsin?\nKo'p bo'lak: kattaroq va tiniqroq chiqadi.", reply_markup=KB([b[:2], b[2:]]))
        elif step[0] == "g":
            n = int(step[1])
            await bot.send_message(chat_id, "Ko'rinishlarini tayyorlayapman... 🔎")
            try:
                raw = bytes(await (await bot.get_file(ud["photo"], **KW)).download_as_bytearray(**KW))
                async with lock:
                    pic, ok = await asyncio.to_thread(picture_preview, raw, n)
                await bot.send_photo(chat_id, pic, caption="Qaysi ko'rinishi yoqdi? 👇", reply_markup=KB([[B(CUTS[k], callback_data=f"q:{n}:{k}") for k in ok]]), **KW)
            except Exception:
                log.exception("Rasm ko'rinishida xato")
                await bot.send_message(chat_id, "Bu rasmni ochib bo'lmadi 😕 Boshqasini yuboring.")
        elif step[0] == "q":
            n = int(step[1])
            ids = [i for i in range(len(MOVES_E)) if not 3 < n < STICKER or i < 2]      # 16-25 bo'lakda har bir kadr qimmat
            b = [B(MOVES_E[i][0], callback_data=f"h:{n}:{step[2]}:{i}") for i in ids]
            kb = KB([b[i:i + 3] for i in range(0, len(b), 3)])
            text = "Effektini tanlang 👇 Eng tinig'i: 🖼 Tinch"
            try:
                raw = bytes(await (await bot.get_file(ud["photo"], **KW)).download_as_bytearray(**KW))
                async with lock:
                    pic = await asyncio.to_thread(effects_preview, raw, step[2], ids)
                await bot.send_photo(chat_id, pic, caption=text, reply_markup=kb, **KW)
            except Exception:
                log.exception("Effektlar rasmi chizilmadi")
                await bot.send_message(chat_id, text, reply_markup=kb)
        elif step[0] == "w":                                 # uslubli ramka uchun ko'rinish
            ud["cut"] = step[1]
            await bot.send_message(chat_id, "Nima yasaymiz?", reply_markup=kind_kb("new"))
        else:
            ud["style"] = f"P:{step[1]}:{step[2]}:{step[3]}"
            ud["show"] = None
            await ask_show(context, chat_id, 0, "s" if int(step[1]) == STICKER else "e")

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
        kb = KB([[B(SHAPES[i][0], callback_data=f"v:{i}") for i in p] for p in ((0, 1), (2, 3), (4,))] + [[B("🎨 Yozuv uslubini o'rganish", callback_data="learn")]])
        note = "\nVideo uzunroq ekan, boshidagi 3 soniyasini olaman." if sec and sec > 5 else ""
        await context.bot.send_message(chat_id, "Zo'r video! Nima qilamiz? 👇" + note, reply_markup=kb)

    async def on_pick(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        chat_id = q.message.chat_id
        ud.pop("title_for", None)
        what, val = q.data.split(":")
        if not (ud.get({"s": "text", "z": "text", "m": "photo", "v": "clip"}[what]) or what == "z" and ud.get("photo")):
            await context.bot.send_message(chat_id, HELLO)
            return
        ud["style"] = val
        ud["next"] = val if what == "z" else None
        if what == "z" and ud.get("photo"):
            await ask_cut(context, chat_id)
            return
        if what == "z":
            name = "🎨 Mening uslubim"
        elif what == "s":
            name = f"{len(STYLES)} xil uslub" if val == "all" else f"{STYLES[int(val)]['emo']} {STYLES[int(val)]['name']}"
        else:
            name = (MOTIONS if what == "m" else SHAPES)[int(val)][0]
        await context.bot.send_message(chat_id, f"Tanlandi: {name}\n\nNima yasaymiz?\n💎 Premium emoji: ishlatish uchun Telegram Premium kerak\n🎟 Stiker: hammada ishlaydi",
                                       reply_markup=kind_kb("again"))

    async def on_again(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        if ud.get("text"):
            await context.bot.send_message(q.message.chat_id, f"«{ud['text']}» uchun uslub tanlang 👇", reply_markup=style_kb(await my_styles(context, q.message.chat_id), ud["tpl"]))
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

    async def my_packs(bot, uid, kind):
        """Foydalanuvchining to'plamlari: [(tartib raqami, nomi, nechta)]."""
        prefix, out, miss, n = PACKS[kind][0], [], 0, 0
        while miss < 3 and n < 60:
            n += 1
            try:
                s = await calm(lambda: bot.get_sticker_set(f"{prefix}{n}_{uid}_by_{bot.username}", **KW))
                out.append((n, s.title, len(s.stickers)))
                miss = 0
            except BadRequest:
                miss += 1
        return out

    async def put(bot, uid, kind, items, target):
        """Tanlangan to'plamga qo'shadi yoki yangisini ochadi. target: {"pack": nomi yoki None, "title": sarlavha}."""
        prefix, title, room, typ = PACKS[kind]
        pack, have = target.get("pack"), 0
        if pack:
            have = len((await calm(lambda: bot.get_sticker_set(pack, **KW))).stickers)
            if have + len(items) > room:
                raise PackFull
        for it in items:
            if pack:
                await calm(lambda: bot.add_sticker_to_set(user_id=uid, name=pack, sticker=it, **KW))
                continue
            first = max([p[0] for p in await my_packs(bot, uid, kind)], default=0) + 1
            for n in range(first, first + 15):
                name = f"{prefix}{n}_{uid}_by_{bot.username}"
                try:
                    await calm(lambda: bot.create_new_sticker_set(user_id=uid, name=name, title=target.get("title") or f"{title} {n}", stickers=[it], sticker_type=typ, **KW))
                    pack = target["pack"] = name
                    break
                except BadRequest as e:                      # o'chirilgan to'plamning nomi band bo'lib qolishi mumkin
                    if "occupied" not in str(e).lower() or n == first + 14:
                        raise
        return pack

    async def on_kind(update, context):
        """Stiker yoki emoji tanlandi: qaysi to'plamga?"""
        q, ud, bot = update.callback_query, context.user_data, context.bot
        await q.answer()
        ud["show"] = None
        if ud.get("text") and ud.get("style") not in (None, "all") and not str(ud["style"]).startswith("T") or ud.get("photo") and ud.get("style") is not None:
            await ask_show(context, q.message.chat_id, 0, q.data[2])
        else:
            await ask_pack(context, q.message.chat_id, q.from_user.id, q.data[2])

    async def ask_show(context, chat_id, which, kind, first=0):
        """which 0: paydo bo'lishi, 1: ketishi."""
        ud, bot, names = context.user_data, context.bot, (INS, OUTS)[which]
        pre = f"i:{kind}:" if which == 0 else f"o:{kind}:{first}:"
        b = [B(names[i][0], callback_data=pre + str(i)) for i in range(1, len(names))]
        rows = [b[i:i + 3] for i in range(0, len(b), 3)]
        rows.append([B("🎲 Tasodifiy", callback_data=pre + "r"), B("⏹ Oddiy", callback_data=pre + "0")])
        if which == 0:
            last = ud.get("last_show")
            if last:
                rows.insert(0, [B(f"🔁 Oldingidek: {INS[last[0]][0]} / {OUTS[last[1]][0]}", callback_data=f"o:{kind}:{last[0]}:{last[1]}")])
            rows.append([B("⏭ Kerak emas, shundoq qilaver", callback_data=f"o:{kind}:0:0")])
        text = "1️⃣ Qanday paydo bo'lsin? 👇" if which == 0 else "2️⃣ Endi qanday ketsin? 👇"
        try:
            ids = context.bot_data.setdefault("demo", {})
            mp4 = ids.get(which)
            if not mp4:
                mp4 = await asyncio.wait_for(asyncio.to_thread(show_demo, which), 60)
            m = await bot.send_animation(chat_id, mp4, filename="harakatlar.mp4", caption=text, reply_markup=KB(rows), **KW)
            if m.animation:
                ids[which] = m.animation.file_id
        except Exception:
            log.exception("Harakatlar namunasi yuborilmadi")
            await bot.send_message(chat_id, text, reply_markup=KB(rows))

    async def on_show(update, context):
        q, ud = update.callback_query, context.user_data
        await q.answer()
        chat_id, step = q.message.chat_id, q.data.split(":")
        if ud.get("style") is None or not (ud.get("text") or ud.get("photo")):
            await context.bot.send_message(chat_id, HELLO)
            return
        names = INS if step[0] == "i" else OUTS
        k = random.randrange(1, len(names)) if step[-1] == "r" else min(int(step[-1]), len(names) - 1)
        if step[0] == "i":
            await ask_show(context, chat_id, 1, step[1], k)
            return
        a = min(int(step[2]), len(INS) - 1)
        ud["show"] = (a, k) if a or k else None
        if ud["show"]:
            ud["last_show"] = ud["show"]
        await ask_pack(context, chat_id, q.from_user.id, step[1])

    async def ask_pack(context, chat_id, uid, kind):
        ud, bot = context.user_data, context.bot
        ud.pop("title_for", None)
        if ud.get("style") is None or not (ud.get("text") or ud.get("photo") or ud.get("clip")):
            await bot.send_message(chat_id, HELLO)
            return
        packs = await my_packs(bot, uid, kind)
        last = ud.get("last_" + kind)
        packs.sort(key=lambda p: (p[0] != last, -p[0]))      # oxirgi ishlatilgani tepada
        rows = [[B(f"➕ {t[:28]} ({c} ta)", callback_data=f"d:{kind}:{n}")] for n, t, c in packs if c < PACKS[kind][2]][:8]
        rows.append([B("🆕 Yangi to'plam ochish", callback_data=f"d:{kind}:new")])
        word = "emoji" if kind == "e" else "stiker"
        await bot.send_message(chat_id, f"Bu {word}ni qayerga qo'shay? 👇" if packs else f"Hali {word} to'plamingiz yo'q, yangisini ochamiz 👇", reply_markup=KB(rows))

    async def on_target(update, context):
        q, ud, bot = update.callback_query, context.user_data, context.bot
        chat_id, (_, kind, where) = q.message.chat_id, q.data.split(":")
        if where == "new" and not ud.get("busy"):
            await q.answer()
            ud["title_for"] = kind
            await bot.send_message(chat_id, "Yangi to'plamga nom yozing ✍️ Masalan: Oilam", reply_markup=KB([[B("Nomsiz davom etish", callback_data=f"d:{kind}:auto")]]))
            return
        ud.pop("title_for", None)
        if ud.get("busy"):
            await q.answer("Oldingisi tayyorlanyapti, biroz kuting ⏳", show_alert=True)
            return
        await q.answer()
        target = {"pack": None if where in ("new", "auto") else f"{PACKS[kind][0]}{where}_{q.from_user.id}_by_{bot.username}"}
        await make(context, chat_id, q.from_user.id, kind, target)

    async def show_emoji(bot, chat_id, pack, parts, cols):
        """Tayyor emojini xabar qilib yuboradi. Telegram bunga faqat bot egasida Premium bo'lsa ruxsat beradi."""
        try:
            ids = [st.custom_emoji_id for st in (await bot.get_sticker_set(pack, **KW)).stickers[-parts:]]
            text, ents = "", []
            for i, e in enumerate(ids):
                if i and i % cols == 0:
                    text += "\n"
                ents.append(MessageEntity("custom_emoji", offset=len(text), length=1, custom_emoji_id=e))
                text += "⭐"
            m = await bot.send_message(chat_id, text, entities=ents, **KW)
            if any(e.type == "custom_emoji" for e in (m.entities or [])):
                return True
            await m.delete()
        except Exception:
            log.exception("Emoji xabari yuborilmadi")
        return False

    async def make(context, chat_id, uid, kind, target):
        ud, bot = context.user_data, context.bot
        text, photo, style = ud.get("text"), ud.get("photo"), ud.get("style")
        clip, sec = ud.get("clip"), ud.get("clip_sec")
        show = ud.get("show") if not clip and style != "all" else None
        if style is None or not (text or photo or clip):
            await bot.send_message(chat_id, HELLO)
            return
        if ud.get("busy"):
            await bot.send_message(chat_id, "Oldingisi tayyorlanyapti, biroz kuting ⏳")
            return
        ud["busy"] = True
        msg = None
        try:
            msg = await bot.send_message(chat_id, "Navbatga qo'yildi... ⏳" if lock.locked() else "Yasayapman... ⏳ 5–10 daqiqa kuting." if style == "all" else "Yasayapman... ⏳ 2–4 daqiqa kuting." if clip or show else "Yasayapman... ⏳ 1–2 daqiqa kuting.")
            async with lock:
                jobs = list(range(len(STYLES))) if style == "all" else [int(style) if str(style).isdigit() else style]
                raw = None
                if photo or clip:
                    raw = bytes(await (await bot.get_file(photo or clip, **KW)).download_as_bytearray(**KW))
                pack, parts, cols, old = None, 1, 0, bool(target.get("pack"))
                for i, j in enumerate(jobs):
                    if len(jobs) > 1:
                        try:
                            await msg.edit_text(f"Yasayapman... ⏳ {i + 1}/{len(jobs)}: {STYLES[j]['name']}")
                        except Exception:
                            pass
                    if str(j).startswith("T"):
                        raw = bytes(await (await bot.get_file(j[3:], **KW)).download_as_bytearray(**KW))
                        tgs = await asyncio.to_thread(template_fill, raw, text, FONTS[int(j[1])])
                        pack = await put(bot, uid, kind, [InputSticker(sticker=tgs, emoji_list=["🎨"], format=StickerFormat.ANIMATED)], target)
                        continue
                    fmt = StickerFormat.VIDEO
                    if str(j).startswith("P:"):
                        _, n, cut, move = j.split(":")
                        vids, moving = await asyncio.to_thread(picture_emoji, raw, int(n), cut, int(move), show)
                        emo, fmt, cols = MOVES_E[int(move)][1], StickerFormat.VIDEO if moving else StickerFormat.STATIC, int(n) if int(n) < STICKER else 0
                    elif text and vector_look(j, kind):
                        emo = style_of(j)["emo"]
                        try:
                            vids, fmt = await asyncio.to_thread(vector_text, text, j, kind, show), StickerFormat.ANIMATED
                        except TemplateError:
                            if not show:
                                raise
                            vids = await asyncio.to_thread(lettering_videos, text, j, kind, show)      # uzun so'z: video qilib
                    elif clip:
                        vids, emo = await asyncio.to_thread(clip_video, raw, j, kind, sec), SHAPES[j][1]
                    elif photo:
                        if not isinstance(j, int) and ud.get("cut"):
                            raw = await asyncio.to_thread(shaped_png, raw, ud["cut"])
                        scene = await asyncio.to_thread(Picture if isinstance(j, int) else StyledPicture, raw, steady(j) if show and not isinstance(j, int) else j, 200 if kind == "e" else 512)
                        scene = Show(scene, *show) if show else scene
                        vids, emo = await asyncio.to_thread(make_videos, scene, 1 if kind == "e" else 0), MOTIONS[j][1] if isinstance(j, int) else "🎨"
                    else:
                        vids, emo = await asyncio.to_thread(lettering_videos, text, j, kind, show), style_of(j)["emo"]
                    parts = len(vids)
                    if text or photo and not isinstance(j, int) and not j.startswith("P:"):
                        vids = [await asyncio.to_thread(sign, v, j) for v in vids]
                    items = [InputSticker(sticker=v, emoji_list=[emo], format=fmt) for v in vids]
                    pack = await put(bot, uid, kind, items, target)
            ud["last_" + kind] = int(re.match(r"[a-z]+(\d+)_", pack).group(1))
            rows = [[B("🎨 Boshqa uslub", callback_data="again")]] if text else []
            rows.append([B("✍️ Yangi yozuv", callback_data="new")])
            more = "\n\n✍️ Yana ism yozing yoki rasm yuboring, shu uslubda davom etaman. Boshqa uslub uchun /start." if ud.get("next") else ""
            if old:
                more += "\n\n👀 Yangisi to'plamda ko'rinmasa: to'plamni ochib «olib tashlash»ni bosing va qaytadan qo'shing. Telegram eski ro'yxatni eslab qoladi."
            if kind == "e":
                shown = style != "all" and await show_emoji(bot, chat_id, pack, parts, cols or parts)
                note = f"\n\nYozuv {parts} ta bo'lakdan iborat. To'plam oxiridagi {parts} tasini ketma-ket bossangiz, so'z to'liq chiqadi." if parts > 1 and style != "all" else ""
                if parts > 1 and style == "all":
                    note = f"\n\nHar bir uslub bir necha bo'lakdan iborat, ketma-ket bossangiz so'z to'liq chiqadi."
                if cols > 1:
                    note = f"\n\n🧩 Rasm {cols}×{cols} bo'lak. Har qatorga {cols} tadan, tartib bilan bosing."
                if shown:
                    note = "\n\n👆 Tepadagi xabarni nusxalab (Copy), istalgan chatga tashlang." + (note if cols > 1 else "")
                rows.insert(0, [B("💎 Emojilarimni ochish", url=f"https://t.me/addemoji/{pack}")])
                await bot.send_message(chat_id, "Premium emoji tayyor! ✅" + note + more, reply_markup=KB(rows))
            else:
                if style != "all":
                    st = (await bot.get_sticker_set(pack, **KW)).stickers[-1]
                    await bot.send_sticker(chat_id, st.file_id, **KW)
                rows.insert(0, [B("🎟 Stikerlarimni ochish", url=f"https://t.me/addstickers/{pack}")])
                await bot.send_message(chat_id, "Stiker tayyor! ✅" + more, reply_markup=KB(rows))
        except PackFull:
            await bot.send_message(chat_id, "Bu to'plam to'lib qoldi 📦 Boshqasini tanlang yoki yangisini oching 👇", reply_markup=kind_kb("new"))
        except TemplateError as e:
            await bot.send_message(chat_id, f"📄 {e}")
        except ValueError as e:
            log.warning("Yasab bo'lmadi: %s", e)
            await bot.send_message(chat_id, NO_BG if clip else "Bu fayldan yasab bo'lmadi 😕 Boshqasini yuboring.")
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

    async def on_ready_zip(context, chat_id, uid, raw):
        """Tayyor animatsiyalar zipi: 100x100 lari Premium emoji, qolganlari stiker bo'ladi."""
        bot = context.bot
        try:
            title, emo, emojis, stickers = ready_zip(raw)
        except (ValueError, zipfile.BadZipFile) as e:
            await bot.send_message(chat_id, f"📦 {e}" if isinstance(e, ValueError) else "📦 Bu zipni ocholmadim. Qayta yuklab, yuboring.")
            return
        await bot.send_message(chat_id, f"«{title}» to'plami tayyorlanyapti... ⏳")
        tag, rows = f"{zlib.crc32(raw):08x}", []
        try:
            for blobs, kind, typ, word, link in ((emojis, "e", StickerType.CUSTOM_EMOJI, "💎 Emojilarni ochish", "addemoji"),
                                                 (stickers, "s", StickerType.REGULAR, "🎟 Stikerni ochish", "addstickers")):
                if not blobs:
                    continue
                pack = f"z{tag}{kind}_{uid}_by_{bot.username}"
                try:
                    have = len((await calm(lambda: bot.get_sticker_set(pack, **KW))).stickers)
                except BadRequest:
                    have = 0
                for blob in blobs[have:]:
                    it = InputSticker(sticker=blob, emoji_list=[emo], format=StickerFormat.ANIMATED if blob[:2] == b"\x1f\x8b" else StickerFormat.VIDEO)
                    if have:
                        await calm(lambda: bot.add_sticker_to_set(user_id=uid, name=pack, sticker=it, **KW))
                    else:
                        await calm(lambda: bot.create_new_sticker_set(user_id=uid, name=pack, title=title, stickers=[it], sticker_type=typ, **KW))
                    have += 1
                if kind == "s":
                    await bot.send_sticker(chat_id, (await bot.get_sticker_set(pack, **KW)).stickers[0].file_id, **KW)
                rows.append([B(word, url=f"https://t.me/{link}/{pack}")])
            note = f"\n\n💎 Premium emoji {len(emojis)} ta. Bitta yozuvning bo'laklari bo'lsa, tartib bilan ketma-ket bosing." if len(emojis) > 1 else ""
            await bot.send_message(chat_id, f"«{title}» tayyor! ✅" + note, reply_markup=KB(rows))
        except Exception:
            log.exception("Zipdan to'plam yasashda xato")
            await bot.send_message(chat_id, "Xatolik bo'ldi 😕 Zipni qayta yuboring, qolgan joyidan davom etadi.")

    async def setup(app):
        try:
            await app.bot.set_my_commands([BotCommand("start", "Yangi yozuv yasash"), BotCommand("uslub", "O'zim uslub yarataman"), BotCommand("rtz", "RTZ emojilari")])
        except Exception:
            log.exception("Buyruqlar ro'yxati o'rnatilmadi")
        asyncio.get_running_loop().run_in_executor(None, ffmpeg_path)
        asyncio.get_running_loop().run_in_executor(None, warm)

    threading.Thread(target=run_http, daemon=True).start()
    asyncio.set_event_loop(asyncio.new_event_loop())      # yangi Python uchun kerak
    app = Application.builder().token(os.environ["BOT_TOKEN"]).post_init(setup).build()
    app.add_handler(CommandHandler(["start", "help", "new", "yozuv"], start))
    app.add_handler(CommandHandler("rtz", on_rtz, block=False))
    app.add_handler(CommandHandler("uslub", on_create, block=False))
    app.add_handler(CallbackQueryHandler(on_create, pattern=r"^u:(new|f:\d+|l:\d+:\d)$", block=False))
    app.add_handler(CallbackQueryHandler(on_pick, pattern=r"^(s:(\d+|all)|m:\d|v:\d|z:\w{35,60})$", block=False))
    app.add_handler(CallbackQueryHandler(on_grid, pattern=r"^(g:[0-59]|q:[1-59]:[cof]|h:[1-59]:[cof]:\d{1,2}|w:[cof])$", block=False))
    app.add_handler(CallbackQueryHandler(on_next_style, pattern=r"^pn$"))
    app.add_handler(CallbackQueryHandler(on_learn, pattern=r"^learn$", block=False))
    app.add_handler(CallbackQueryHandler(on_move, pattern=r"^p:", block=False))
    app.add_handler(CallbackQueryHandler(on_accept, pattern=r"^a:"))
    app.add_handler(CallbackQueryHandler(on_kind, pattern=r"^k:[es]$", block=False))
    app.add_handler(CallbackQueryHandler(on_show, pattern=r"^(i:[es]:(\d{1,2}|r)|o:[es]:\d{1,2}:(\d{1,2}|r))$", block=False))
    app.add_handler(CallbackQueryHandler(on_target, pattern=r"^d:[es]:(\d{1,2}|new|auto)$", block=False))
    app.add_handler(CallbackQueryHandler(on_again, pattern=r"^again$"))
    app.add_handler(CallbackQueryHandler(on_new, pattern=r"^new$"))
    app.add_handler(MessageHandler(filters.VIDEO | filters.VIDEO_NOTE | filters.ANIMATION | filters.Document.VIDEO, on_video))
    app.add_handler(CallbackQueryHandler(on_template_font, pattern=r"^tf:[0-7]$"))
    app.add_handler(CallbackQueryHandler(on_template_pick, pattern=r"^t:\d$"))
    app.add_handler(MessageHandler(filters.Document.ALL & ~filters.Document.IMAGE & ~filters.Document.VIDEO, on_template, block=False))
    app.add_handler(MessageHandler(filters.Sticker.ALL, on_sticker, block=False))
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


if __name__ == "__main__" and sys.argv[1:2] == ["--cut"]:
    cut_main(*sys.argv[2:4])
elif __name__ == "__main__":
    main()
