"""Qiyofa chizish va 40 ta stiker yasash moduli (Pillow, bepul, tarmoqsiz)."""
import io
import math
import os
import zipfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = 1024
INK = (45, 35, 35, 255)
WHITE = (255, 255, 255, 255)
TEAR = (110, 185, 255, 255)
MOUTH = (110, 25, 40, 255)
TONGUE = (240, 110, 130, 255)
NAVY = (12, 30, 90, 255)
YELLOW = (255, 214, 40, 255)

# ---------------------------------------------------------------- ranglar
# Kataloglardagi rasmlardan olingan ranglar (raqam bo'yicha)
SKIN = [(254, 226, 209), (249, 200, 163), (233, 172, 118), (193, 119, 78), (136, 83, 59)]
HCOLOR = [
    (46, 46, 47), (91, 57, 41), (89, 82, 78), (116, 69, 50), (170, 120, 78),
    (162, 120, 83), (231, 196, 127), (231, 213, 170), (204, 190, 169), (187, 92, 52),
    (135, 39, 43), (200, 200, 200), (242, 178, 193), (51, 156, 189), (46, 127, 87),
]
EYES = [
    (46, 39, 36), (76, 48, 37), (105, 61, 37), (137, 97, 58), (122, 76, 49),
    (165, 108, 55), (171, 117, 56), (140, 132, 55), (85, 119, 62), (139, 154, 92),
    (110, 109, 52), (44, 118, 83), (82, 133, 175), (50, 72, 116), (102, 120, 139),
    (112, 117, 125), (93, 75, 136), (53, 140, 151), (161, 168, 176), ((82, 133, 175), (150, 100, 50)),
]

# ---------------------------------------------------------------- soch uslublari (1..40)
HAIR_STYLE = {
    1: "buzz", 2: "spiky", 3: "side", 4: "curly", 5: "side", 6: "spiky", 7: "side", 8: "wavy",
    9: "crop", 10: "curly", 11: "fringe", 12: "curly", 13: "fringe", 14: "spiky", 15: "bun",
    16: "side", 17: "wavy", 18: "side", 19: "flat", 20: "braids", 21: "dread", 22: "spiky",
    23: "wavy", 24: "fringe", 25: "bald", 26: "crop", 27: "fringe", 28: "wavy", 29: "side",
    30: "side", 31: "crop", 32: "curly", 33: "fringe", 34: "crop", 35: "buzz", 36: "long",
    37: "side", 38: "curly", 39: "wavy", 40: "side",
}

# ---------------------------------------------------------------- soqol turlari (1..35)
# (tur, mo'ylov bormi) turlar: full, fullL, stub, mus, musL, hbar, goat, soul, strap, vdyke, mutton, circle, fu
BEARD_STYLE = {
    1: "full", 2: "stub", 3: "stub", 4: "musL", 5: "mus", 6: "hbar", 7: "full", 8: "goat",
    9: "strap", 10: "circle", 11: "circle", 12: "hbar", 13: "musL", 14: "circle", 15: "musL",
    16: "mutton", 17: "vdyke", 18: "circle", 19: "full", 20: "full", 21: "fullL", 22: "mutton",
    23: "soul", 24: "vdyke", 25: "fullL", 26: "full", 27: "musL", 28: "goat", 29: "strap",
    30: "mus", 31: "stub", 32: "fullL", 33: "vdyke", 34: "fu", 35: "full",
}

# shlyapa joylashuvi: raqam -> (kenglik, pastki chegara y)
HAT_DEFAULT = (690, 372)
HAT_POS = {
    4: (820, 350), 7: (720, 580), 8: (720, 385), 9: (820, 350), 10: (820, 350), 12: (540, 335),
    15: (840, 380), 18: (720, 360), 19: (860, 360), 20: (620, 330), 21: (660, 368), 24: (820, 380),
    26: (780, 590), 27: (720, 345), 28: (740, 365), 29: (780, 365), 3: (640, 385), 11: (640, 385),
    16: (640, 385), 25: (640, 385), 13: (720, 360),
}

# (kalit, emoji, izoh shabloni)  -- eski nomlar bilan mos
EMOTIONS = [("happy", "😀", "{n}")]

DEFAULT_CFG = {
    "skin": 2, "hair": 3, "hcolor": 2, "eyes": 2,
    "glasses": 0, "hat": 0, "beard": 0, "outfit": 2, "shoes": 1,
}


# ---------------------------------------------------------------- yordamchilar
_zip = None
_cache = {}


def asset(path):
    """data.zip (yoki yonidagi papka) ichidan rasmni oladi."""
    global _zip
    if path in _cache:
        return _cache[path]
    img = None
    p = os.path.join(HERE, path)
    if os.path.exists(p):
        img = Image.open(p)
    else:
        if _zip is None:
            _zip = zipfile.ZipFile(os.path.join(HERE, "data.zip"))
        img = Image.open(io.BytesIO(_zip.read(path)))
    img = img.convert("RGBA")
    _cache[path] = img
    return img


def catalog_bytes(name):
    p = os.path.join(HERE, "catalog", name + ".jpg")
    if os.path.exists(p):
        with open(p, "rb") as f:
            return f.read()
    global _zip
    if _zip is None:
        _zip = zipfile.ZipFile(os.path.join(HERE, "data.zip"))
    return _zip.read(f"catalog/{name}.jpg")


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def load_font(size):
    paths = [
        os.path.join(HERE, "font.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    ]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _head_mask(grow=0):
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).ellipse((237 - grow, 200 - grow, 787 + grow, 780 + grow), fill=255)
    return m


def _poly_mask(pts):
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m


def _smooth_poly(pts, blur=16):
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    m = m.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: 255 if v > 128 else 0)
    return m.filter(ImageFilter.GaussianBlur(1.2))


def _paint(img, color, mask):
    img.paste(Image.new("RGBA", (S, S), tuple(color)[:3] + (255,)), (0, 0), mask)


def _line(d, p1, p2, w, col):
    d.line([p1, p2], fill=col, width=w)
    r = w // 2
    for x, y in (p1, p2):
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def _heart(d, cx, cy, r, col):
    d.ellipse((cx - r * 1.8, cy - r * 1.3, cx, cy + r * 0.5), fill=col)
    d.ellipse((cx, cy - r * 1.3, cx + r * 1.8, cy + r * 0.5), fill=col)
    d.polygon([(cx - r * 1.75, cy - r * 0.15), (cx + r * 1.75, cy - r * 0.15), (cx, cy + r * 1.9)], fill=col)


def _open_eye(d, x, y, w, h, ir, pr, col, dx=0, dy=0, shine=1):
    d.ellipse((x - w, y - h, x + w, y + h), fill=WHITE, outline=INK, width=6)
    d.ellipse((x - ir + dx, y - ir + dy, x + ir + dx, y + ir + dy), fill=col)
    d.ellipse((x - pr + dx, y - pr + dy, x + pr + dx, y + pr + dy), fill=(15, 15, 20, 255))
    d.ellipse((x + 6 + dx, y - 20 + dy, x + 20 + dx, y - 6 + dy), fill=WHITE)
    if shine > 1:
        d.ellipse((x - 22 + dx, y + 6 + dy, x - 8 + dx, y + 20 + dy), fill=WHITE)


def _drop(d, x, y, s, col=TEAR):
    d.ellipse((x - s * 0.6, y - s * 0.2, x + s * 0.6, y + s), fill=col)
    d.polygon([(x - s * 0.58, y + s * 0.1), (x + s * 0.58, y + s * 0.1), (x, y - s * 0.9)], fill=col)


BROWS = {
    "happy": ((355, 415, 465, 410), (559, 410, 669, 415)),
    "laugh": ((355, 395, 465, 390), (559, 390, 669, 395)),
    "love": ((355, 415, 465, 410), (559, 410, 669, 415)),
    "sad": ((350, 440, 465, 395), (559, 395, 674, 440)),
    "cry": ((350, 445, 465, 400), (559, 400, 674, 445)),
    "angry": ((345, 395, 470, 445), (554, 445, 679, 395)),
    "surprise": ((355, 370, 465, 360), (559, 360, 669, 370)),
    "sleepy": ((355, 430, 465, 435), (559, 435, 669, 430)),
    "wink": ((355, 415, 465, 410), (559, 385, 669, 390)),
    "shy": ((355, 428, 465, 412), (559, 412, 669, 428)),
    "scared": ((350, 400, 465, 372), (559, 372, 674, 400)),
    "bored": ((355, 425, 465, 422), (559, 422, 669, 425)),
    "smirk": ((355, 420, 465, 416), (559, 372, 669, 388)),
    "plead": ((350, 440, 465, 392), (559, 392, 674, 440)),
}


# ---------------------------------------------------------------- soch
def _hair_back(img, d, style, hair):
    if style == "long":
        d.rounded_rectangle((205, 250, 819, 930), radius=250, fill=hair)
    elif style == "wavy":
        d.rounded_rectangle((218, 250, 806, 790), radius=230, fill=hair)
    elif style == "dread":
        for x0, x1 in ((250, 175), (285, 225), (740, 799), (775, 849)):
            _line(d, (x0, 400), (x1, 700), 54, hair)
    elif style == "braids":
        _line(d, (780, 430), (815, 800), 56, hair)
        for k in range(4):
            d.ellipse((787 - 6, 480 + k * 80, 843 - 6, 530 + k * 80), outline=shade(hair, 0.6), width=5)


def _hair_front(img, d, style, hair):
    lighter = mix(hair, (255, 255, 255), 0.18)
    head14 = _head_mask(14)
    if style == "bald":
        return
    if style == "buzz":
        pts = [(0, 0), (1024, 0), (1024, 380), (770, 380), (700, 335), (512, 318), (324, 335), (254, 380), (0, 380)]
        _paint(img, mix(hair, SKIN_CUR[0], 0.45), ImageChops.multiply(head14, _poly_mask(pts)))
        return
    if style in ("crop", "bun", "braids"):
        pts = [(0, 0), (1024, 0), (1024, 520), (795, 520), (745, 425), (650, 372), (512, 350), (374, 372), (279, 425), (229, 520), (0, 520)]
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        if style == "crop":
            for x in (400, 470, 540, 610):
                d.polygon([(x - 38, 360), (x + 38, 360), (x + 6, 412)], fill=hair)
        if style == "bun":
            d.ellipse((422, 55, 602, 235), fill=hair)
            d.ellipse((452, 85, 532, 165), fill=lighter)
        if style == "braids":
            for k in range(-3, 4):
                d.line([(512 + k * 58, 200), (512 + k * 86, 345)], fill=shade(hair, 0.55), width=7)
        return
    if style == "side":
        pts = [(0, 0), (1024, 0), (1024, 520), (795, 520), (748, 410), (660, 345), (540, 360), (420, 405), (300, 430), (229, 520), (0, 520)]
        _paint(img, hair, _smooth_poly([(250, 430), (252, 310), (292, 215), (372, 150), (480, 112), (610, 118), (705, 160), (762, 240), (785, 340), (790, 440)]))
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        d.arc((320, 135, 720, 400), 205, 285, fill=lighter, width=18)
        d.arc((300, 190, 640, 440), 215, 265, fill=shade(hair, 0.7), width=10)
        return
    if style == "flat":
        pts = [(0, 0), (1024, 0), (1024, 520), (795, 520), (745, 415), (512, 385), (279, 415), (229, 520), (0, 520)]
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        d.rounded_rectangle((292, 105, 732, 330), radius=40, fill=hair)
        return
    if style == "spiky":
        pts = [(0, 0), (1024, 0), (1024, 500), (795, 500), (745, 420), (512, 365), (279, 420), (229, 500), (0, 500)]
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        for ax, ay in ((262, 210), (340, 150), (425, 110), (512, 90), (599, 110), (684, 150), (762, 210)):
            d.polygon([(ax - 58, 345), (ax, ay), (ax + 58, 345)], fill=hair)
        return
    if style == "curly":
        pts = [(0, 0), (1024, 0), (1024, 470), (795, 470), (730, 400), (512, 370), (294, 400), (229, 470), (0, 470)]
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        for a in range(185, 360, 13):
            x = 512 + 300 * math.cos(math.radians(a))
            y = 430 + 275 * math.sin(math.radians(a))
            d.ellipse((x - 64, y - 64, x + 64, y + 64), fill=hair)
        for a in range(200, 345, 24):
            x = 512 + 215 * math.cos(math.radians(a))
            y = 430 + 190 * math.sin(math.radians(a))
            d.ellipse((x - 58, y - 58, x + 58, y + 58), fill=hair)
        return
    if style == "fringe":
        d.ellipse((260, 130, 764, 400), fill=hair)
        pts = [(0, 0), (1024, 0), (1024, 540), (795, 540), (770, 450), (700, 425), (324, 425), (254, 450), (229, 540), (0, 540)]
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        for x in range(330, 700, 62):
            d.polygon([(x - 31, 410), (x + 31, 410), (x, 452)], fill=hair)
        return
    if style in ("wavy", "long"):
        pts = [(0, 0), (1024, 0), (1024, 560), (795, 560), (748, 420), (660, 350), (512, 392), (400, 345), (290, 430), (229, 560), (0, 560)]
        d.ellipse((250, 120, 774, 420), fill=hair)
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        bottom = 700 if style == "wavy" else 800
        d.polygon([(232, 400), (292, 440), (300, bottom - 40), (222, bottom)], fill=hair)
        d.polygon([(792, 400), (732, 440), (724, bottom - 40), (802, bottom)], fill=hair)
        d.arc((330, 170, 700, 400), 205, 290, fill=lighter, width=16)
        return
    if style == "dread":
        pts = [(0, 0), (1024, 0), (1024, 470), (795, 470), (740, 405), (512, 370), (284, 405), (229, 470), (0, 470)]
        _paint(img, hair, ImageChops.multiply(head14, _poly_mask(pts)))
        for k, x in enumerate(range(270, 760, 70)):
            _line(d, (x, 300), (x + (k - 3) * 16, 130 - (k % 2) * 25), 52, hair)
        return


SKIN_CUR = [(255, 224, 196)]


# ---------------------------------------------------------------- soqol
def _beard(img, d, style, bcol, face):
    hm = _head_mask(10)
    if style in ("full", "fullL"):
        low = 690 if style == "full" else 800
        pts = [(0, 1024), (1024, 1024), (1024, 520), (790, 520), (730, 640), (600, 668), (512, 650), (424, 668), (294, 640), (234, 520), (0, 520)]
        m = ImageChops.multiply(hm, _poly_mask(pts))
        if style == "fullL":
            _paint(img, bcol, _smooth_poly([(262, 600), (762, 600), (744, 790), (690, 890), (512, 945), (334, 890), (280, 790)], 22))
        _paint(img, bcol, m)
        d.ellipse((440, 650, 584, 705), fill=face)  # og'iz atrofi
        d.arc((440, 560, 584, 640), 200, 340, fill=bcol, width=26)  # mo'ylov
        d.ellipse((444, 588, 580, 632), fill=bcol)
        d.line([(478, 676), (546, 676)], fill=shade(face, 0.6), width=8)
        return
    if style == "stub":
        pts = [(0, 1024), (1024, 1024), (1024, 540), (790, 540), (730, 645), (512, 600), (294, 645), (234, 540), (0, 540)]
        m = ImageChops.multiply(_head_mask(0), _poly_mask(pts)).point(lambda v: int(v * 0.42))
        _paint(img, bcol, m)
        return
    if style in ("mus", "musL", "hbar", "fu", "vdyke", "circle", "goat", "soul"):
        w = {"mus": 62, "musL": 92, "hbar": 92, "fu": 78, "vdyke": 82, "circle": 80, "goat": 0, "soul": 0}[style]
        if w:
            d.ellipse((512 - w - 6, 590, 512 + 6, 636), fill=bcol)
            d.ellipse((512 - 6, 590, 512 + w + 6, 636), fill=bcol)
            if style == "hbar":
                for sgn in (-1, 1):
                    d.arc((512 + sgn * (w + 6) - 36, 560, 512 + sgn * (w + 6) + 36, 640), 90 if sgn > 0 else 270, 270 if sgn > 0 else 450, fill=bcol, width=14)
            if style == "fu":
                for sgn in (-1, 1):
                    _line(d, (512 + sgn * w, 615), (512 + sgn * (w + 20), 800), 20, bcol)
        if style in ("goat", "vdyke", "circle", "soul"):
            if style == "circle":
                d.ellipse((462, 664, 562, 770), outline=bcol, width=36)
            elif style == "soul":
                d.ellipse((492, 665, 532, 705), fill=bcol)
            else:
                d.polygon([(466, 668), (558, 668), (536, 790 if style == "goat" else 770), (512, 820 if style != "goat" else 800), (488, 790)], fill=bcol)
        return
    if style == "strap":
        pts = [(237, 560), (789, 560), (770, 640), (512, 790), (254, 640)]
        m = ImageChops.multiply(hm, _poly_mask(pts))
        inner = Image.new("L", (S, S), 0)
        ImageDraw.Draw(inner).ellipse((300, 410, 724, 735), fill=255)
        m = ImageChops.subtract(m, inner)
        _paint(img, bcol, m)
        return
    if style == "mutton":
        for sgn in (-1, 1):
            x = 512 + sgn * 255
            d.polygon([(x - sgn * 12, 480), (x + sgn * 28, 480), (x + sgn * 10, 680), (x - sgn * 85, 690)], fill=bcol)
        return


# ---------------------------------------------------------------- qismlarni qo'yish
def _paste_sprite(img, spr, cx, bottom=None, top=None, width=600, cy=None):
    w, h = spr.size
    nh = int(h * width / w)
    spr2 = spr.resize((width, nh), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=70, threshold=2))
    x = int(cx - width / 2)
    if top is not None:
        y = int(top)
    elif cy is not None:
        y = int(cy - nh / 2)
    else:
        y = int(bottom - nh)
    img.alpha_composite(spr2, (x, y)) if (x >= 0 and y >= 0 and x + width <= S and y + nh <= S) else _paste_clip(img, spr2, x, y)


def _paste_clip(img, spr, x, y):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(spr, (x, y))
    img.alpha_composite(layer)


def _outfit_sprite(no):
    spr = asset(f"assets/outfit_{no}.png")
    w, h = spr.size
    return spr.crop((0, 0, w, int(h * 0.84)))  # tagidagi raqamni olib tashlaymiz


def render_bust(cfg, emo="happy", body=True):
    """Gavdaning yuqori qismi (bosh + elka) — shaffof S x S rasm."""
    c = {**DEFAULT_CFG, **cfg}
    skin = SKIN[c["skin"] - 1]
    SKIN_CUR[0] = skin
    skin_d = shade(skin, 0.86)
    face = skin
    if emo == "angry":
        face = mix(skin, (225, 80, 70), 0.38)
    elif emo == "scared":
        face = mix(skin, (205, 225, 235), 0.45)
    hair = HCOLOR[c["hcolor"] - 1]
    ecol = EYES[c["eyes"] - 1]
    style = HAIR_STYLE[c["hair"]]

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    _hair_back(img, d, style, hair)

    if body:
        _paste_sprite(img, _outfit_sprite(c["outfit"]), 512, top=685, width=720)
        d = ImageDraw.Draw(img)

    d.rectangle((442, 690, 582, 800), fill=skin_d)
    d.ellipse((215, 440, 295, 560), fill=face)
    d.ellipse((729, 440, 809, 560), fill=face)
    d.ellipse((237, 200, 787, 780), fill=face)
    d.arc((482, 545, 542, 585), 20, 160, fill=shade(face, 0.86), width=8)
    if c["hat"] == 23:  # balaklava: yuz belgilari ustiga chiziladi
        _paste_sprite(img, asset("assets/hat_23.png"), 512, width=560, top=118)
        d = ImageDraw.Draw(img)

    lx, rx, ey = 410, 614, 500
    ecols = ecol if isinstance(ecol[0], tuple) else (ecol, ecol)
    el, er = ecols
    if emo == "laugh":
        for x in (lx, rx):
            d.arc((x - 52, ey - 30, x + 52, ey + 50), 200, 340, fill=INK, width=18)
    elif emo == "love":
        for x in (lx, rx):
            _heart(d, x, ey, 32, (230, 50, 90, 255))
    elif emo == "cry":
        for a, b, cc in (((365, 462), (445, 500), (365, 538)), ((659, 462), (579, 500), (659, 538))):
            _line(d, a, b, 16, INK)
            _line(d, b, cc, 16, INK)
    elif emo == "sleepy":
        for x in (lx, rx):
            d.arc((x - 50, ey - 40, x + 50, ey + 30), 20, 160, fill=INK, width=16)
    elif emo == "wink":
        d.arc((lx - 52, ey - 30, lx + 52, ey + 50), 200, 340, fill=INK, width=18)
        _open_eye(d, rx, ey, 46, 54, 32, 14, er)
    elif emo == "sad":
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey, 48, 56, 38, 12, col, dy=10)
            d.ellipse((x - 22, ey - 2, x - 8, ey + 12), fill=WHITE)
            d.arc((x - 48, ey - 56, x + 48, ey + 10), 200, 340, fill=INK, width=14)
    elif emo == "angry":
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey + 8, 46, 32, 28, 13, col)
    elif emo == "surprise":
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey, 60, 70, 30, 10, col)
    elif emo == "shy":
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey, 46, 54, 30, 13, col, dx=-14, dy=16)
    elif emo == "scared":
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey, 64, 76, 26, 8, col)
    elif emo == "bored":
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey, 46, 54, 32, 14, col)
            d.rectangle((x - 60, ey - 66, x + 60, ey - 4), fill=face)
            d.line([(x - 50, ey - 4), (x + 50, ey - 4)], fill=INK, width=13)
    elif emo == "plead":
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey + 6, 60, 68, 46, 22, col, shine=2)
    else:  # happy, smirk
        for x, col in ((lx, el), (rx, er)):
            _open_eye(d, x, ey, 46, 54, 32, 14, col)

    brow = shade(hair, 0.72) + (255,)
    if hair[0] > 190 and hair[1] > 150:
        brow = shade(hair, 0.55) + (255,)
    bw = 22 if emo == "angry" else 16
    for x1, y1, x2, y2 in BROWS[emo]:
        _line(d, (x1, y1), (x2, y2), bw, brow)

    if emo == "cry":
        for x, sgn in ((lx, -1), (rx, 1)):
            _line(d, (x + sgn * 10, 548), (x + sgn * 38, 740), 34, TEAR)
            _drop(d, x + sgn * 44, 770, 26)

    if emo == "happy":
        d.pieslice((422, 570, 602, 730), 0, 180, fill=MOUTH)
        d.rectangle((438, 650, 586, 672), fill=WHITE)
        d.ellipse((482, 696, 542, 726), fill=TONGUE)
    elif emo == "laugh":
        d.pieslice((402, 555, 622, 790), 0, 180, fill=MOUTH)
        d.ellipse((462, 712, 562, 770), fill=TONGUE)
        d.rectangle((420, 672, 604, 700), fill=WHITE)
    elif emo == "love":
        d.arc((412, 560, 612, 700), 20, 160, fill=INK, width=18)
    elif emo == "sad":
        d.arc((432, 655, 592, 735), 200, 340, fill=INK, width=18)
        _drop(d, 392, 575, 30)
    elif emo == "cry":
        d.pieslice((437, 640, 587, 780), 180, 360, fill=MOUTH)
        d.ellipse((475, 700, 549, 725), fill=TONGUE)
    elif emo == "angry":
        d.rounded_rectangle((438, 648, 586, 714), radius=20, fill=WHITE, outline=INK, width=8)
        for x in (475, 512, 549):
            d.line([(x, 650), (x, 712)], fill=INK, width=6)
        d.line([(440, 681), (584, 681)], fill=INK, width=6)
    elif emo == "surprise":
        d.ellipse((460, 600, 564, 725), fill=MOUTH, outline=INK, width=8)
        d.ellipse((485, 680, 539, 718), fill=TONGUE)
    elif emo == "sleepy":
        d.ellipse((485, 622, 539, 682), fill=MOUTH, outline=INK, width=6)
    elif emo == "wink":
        d.ellipse((488, 668, 562, 735), fill=TONGUE)
        d.line([(525, 672), (525, 705)], fill=shade(TONGUE[:3], 0.8) + (255,), width=5)
        d.arc((412, 560, 612, 700), 20, 160, fill=INK, width=18)
    elif emo == "shy":
        d.arc((462, 615, 562, 685), 20, 160, fill=INK, width=14)
    elif emo == "scared":
        d.ellipse((447, 598, 577, 745), fill=MOUTH, outline=INK, width=8)
        d.rectangle((482, 622, 542, 644), fill=WHITE)
    elif emo == "bored":
        _line(d, (452, 690), (572, 690), 14, INK)
    elif emo == "smirk":
        pts = [(440, 672), (480, 694), (540, 696), (600, 650)]
        d.line(pts, fill=INK, width=16, joint="curve")
        d.ellipse((592, 640, 612, 660), fill=INK)
    elif emo == "plead":
        d.arc((462, 668, 562, 722), 200, 340, fill=INK, width=14)

    if emo in ("love", "shy", "laugh", "wink", "plead"):
        big = 46 if emo == "shy" else 38
        for x in (350, 674):
            d.ellipse((x - big, 565, x + big, 612), fill=(245, 150, 160, 255))
    if emo == "shy":
        for x in (330, 690):
            for k in range(3):
                d.line([(x - 30 + k * 26, 580), (x - 10 + k * 26, 600)], fill=(220, 70, 100, 255), width=6)

    # soqol
    if c["beard"]:
        bcol = shade(hair, 0.9)
        _beard(img, d, BEARD_STYLE[c["beard"]], bcol, face)
        d = ImageDraw.Draw(img)

    # soch (oldi)
    if c["hat"] != 23:
        _hair_front(img, d, style, hair)
    d = ImageDraw.Draw(img)

    # ko'zoynak
    if c["glasses"]:
        g = asset(f"assets/glasses_{c['glasses']}.png")
        _paste_sprite(img, g, 512, width=540, cy=ey + 6)

    # bosh kiyim
    if c["hat"] and c["hat"] != 23:
        no = c["hat"]
        hat = asset(f"assets/hat_{no}.png")
        if no == 23:
            pass
        elif no in (15, 24):
            hw_, hh_ = hat.size
            _paste_sprite(img, hat.crop((0, 0, hw_, int(hh_ * 0.6))), 512, width=820, bottom=385)
        else:
            width, bottom = HAT_POS.get(no, HAT_DEFAULT)
            _paste_sprite(img, hat, 512, width=width, bottom=bottom)
        d = ImageDraw.Draw(img)

    # kayfiyat belgilari
    if emo == "love":
        for hx, hy, hr in ((170, 320, 26), (860, 380, 22), (815, 190, 18), (205, 520, 16)):
            _heart(d, hx, hy, hr, (240, 80, 120, 255))
    elif emo == "laugh":
        for x in (315, 709):
            _drop(d, x, 545, 34)
    elif emo == "angry":
        red = (220, 45, 40, 255)
        for ang in (45, 135, 225, 315):
            d.arc((790, 215, 880, 305), ang - 32, ang + 32, fill=red, width=16)
    elif emo == "scared":
        _drop(d, 720, 330, 40)
        _drop(d, 300, 400, 30)
    elif emo == "surprise":
        for ang in (-70, -90, -110):
            cx, cy = 512, 450
            d.line(
                [(cx + 330 * math.cos(math.radians(ang)), cy + 330 * math.sin(math.radians(ang))),
                 (cx + 400 * math.cos(math.radians(ang)), cy + 400 * math.sin(math.radians(ang)))],
                fill=INK, width=14,
            )
    return img


# ---------------------------------------------------------------- to'liq gavda (obraz)
def _sample_color(spr, fy0=0.55, fy1=0.8):
    w, h = spr.size
    reg = spr.crop((int(w * 0.3), int(h * fy0), int(w * 0.7), int(h * fy1)))
    px = [p for p in reg.getdata() if p[3] > 200]
    if not px:
        return (60, 60, 70)
    px.sort(key=lambda p: sum(p[:3]))
    p = px[len(px) // 2]
    return p[:3]


LEGS = {15: (225, 205, 170), 20: (238, 238, 228), 25: (245, 245, 245), 32: (245, 245, 245), 35: (40, 40, 45)}


def render_look(cfg, emo="happy"):
    """Tanlangan obraz: bosh + forma + oyoq kiyim (to'liq gavda)."""
    c = {**DEFAULT_CFG, **cfg}
    W, H = 900, 1200
    img = Image.new("RGBA", (W, H), (220, 238, 244, 255))
    dd = ImageDraw.Draw(img)
    for k in range(0, 6):
        dd.ellipse((-200 + k * 20, 780 + k * 12, W + 200 - k * 20, 1300 - k * 4), fill=(205 + k * 3, 228 + k * 2, 236 + k, 255))

    full = asset(f"assets/outfit_{c['outfit']}.png")
    fw, fh = full.size
    top_part = full.crop((0, 0, fw, int(fh * 0.78)))
    sc = min(400 / fw, 430 / top_part.size[1])
    tw = int(fw * sc)
    th = int(top_part.size[1] * sc)
    body = top_part.resize((tw, th), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    body_top = 478
    pcol = LEGS.get(c["outfit"]) or _sample_color(top_part, 0.6, 0.78)
    leg_top = min(body_top + th - 50, 930)
    for lx in (418, 482):
        dd.rectangle((lx - 30, leg_top, lx + 30, 960), fill=pcol + (255,))
    img.alpha_composite(body, (450 - tw // 2, body_top))
    skin = SKIN[c["skin"] - 1]
    dd = ImageDraw.Draw(img)

    shoe = asset(f"assets/shoes_{c['shoes']}.png")
    sw = 210
    sh = int(shoe.size[1] * sw / shoe.size[0])
    s1 = shoe.resize((sw, sh), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    s2 = s1.transpose(Image.FLIP_LEFT_RIGHT)
    img.alpha_composite(s2, (405 - sw // 2 - 36, 975 - sh // 2 - 18))
    img.alpha_composite(s1, (495 - sw // 2 + 36, 975 - sh // 2 - 18))

    bust = render_bust(cfg, emo, body=False)
    head = bust.crop((130, 20, 894, 850))
    hw = 430
    hh = int(head.size[1] * hw / head.size[0])
    head = head.resize((hw, hh), Image.LANCZOS)
    nk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(nk).rectangle((424, 440, 476, 520), fill=shade(skin, 0.86) + (255,))
    img.alpha_composite(nk)
    img.alpha_composite(head, (450 - hw // 2, 40))
    return img.convert("RGB")


def render_part(cfg_unused=None):
    return None


# ---------------------------------------------------------------- 40 ta stiker
# (kayfiyat, [(emoji, x, y, o'lcham)], izoh shabloni, ko'zoynak(ixtiyoriy))
L, R, BL, BR = 0, 1, 2, 3
POS = {L: (20, 30), R: (744, 30), BL: (30, 430), BR: (764, 430)}

STICKERS = [
    # 1-10
    ("happy", [("🎉", L), ("✨", R)], "Kutib oling, {n} tashrif buyurmoqda!", None, "👋"),
    ("happy", [("📱", L), ("📶", R)], "Diqqat, {n} online!", None, "📱"),
    ("laugh", [("🎊", L), ("🎉", R)], "{n} yana qaytdi!", None, "🎉"),
    ("wink", [("💡", L), ("📖", R)], "{n} hammasini biladi!", 3, "💡"),
    ("happy", [("🎤", L), ("💬", R)], "{n} gap boshladi!", None, "🎤"),
    ("shy", [("🤭", L), ("💬", R)], "{n} sizga bir gap aytmoqchi!", None, "🤫"),
    ("bored", [("📱", L), ("❓", R)], "{n} ko'rdi, lekin javob bermadi!", None, "😒"),
    ("wink", [("✨", L), ("🌈", R)], "{n} bugun boshqacha!", None, "🌈"),
    ("smirk", [("💪", L), ("🔥", R)], "{n} keldi, endi boshladik!", None, "😏"),
    ("happy", [("👍", L), ("🛡️", R)], "{n} bor — muammo yo'q!", 2, "😎"),
    # 11-20
    ("plead", [("💭", L), ("❤️", R)], "{n} sizni sog'indi.", None, "🥺"),
    ("surprise", [("🔍", L), ("❓", R)], "{n} sizni izlayapti.", None, "🔍"),
    ("bored", [("⏳", L), ("🕒", R)], "{n} sizni kutyapti.", None, "⏳"),
    ("sad", [("💔", L), ("☁️", R)], "{n} sizdan xafa bo'ldi.", None, "😞"),
    ("happy", [("🤝", L), ("⭐", R)], "{n} sizga ishonadi.", None, "🤝"),
    ("happy", [("💬", L), ("📞", R)], "{n} siz bilan gaplashmoqchi.", None, "📞"),
    ("wink", [("💭", L), ("❤️", R)], "{n} sizni eslab qoldi.", None, "💭"),
    ("happy", [("👋", L), ("✉️", R)], "{n} sizga salom yo'lladi.", None, "👋"),
    ("sad", [("📩", L), ("⏳", R)], "{n} sizdan xabar kutmoqda.", None, "📩"),
    ("love", [("💞", L), ("📌", R)], "{n} sizni unutgani yo'q.", None, "💞"),
    # 21-30
    ("sad", [("☁️", L), ("💧", R)], "{n} xafa", None, "😔"),
    ("angry", [("💢", L), ("🔥", R)], "{n}ning jahli chiqyapti", None, "😡"),
    ("sleepy", [("🪫", L), ("☕", R)], "{n} charchadi", None, "😩"),
    ("happy", [("💻", L), ("📁", R)], "{n} ishda", None, "💻"),
    ("happy", [("📚", L), ("✏️", R)], "{n} o'qishda", 3, "📚"),
    ("happy", [("🍔", L), ("🥤", R)], "{n} ovqatlanyapti", None, "🍔"),
    ("sleepy", [("🌙", L), ("💤", R)], "{n} uxlayapti", None, "😴"),
    ("happy", [("☕", L), ("🌴", R)], "{n} dam olyapti", None, "☕"),
    ("happy", [("🚗", BL), ("💨", R)], "{n} yo'lda", None, "🚗"),
    ("laugh", [("🎶", L), ("✨", R)], "{n}ning kayfiyati zo'r", None, "🎶"),
    # 31-40
    ("happy", [("💵", L), ("💰", R)], "{n}ga pul kerak", None, "💰"),
    ("shy", [("🎁", L), ("✨", R)], "{n} sovg'a olishni xohlayapti", None, "🎁"),
    ("happy", [("✈️", L), ("🧳", R)], "{n} sayohat qilishni istayapti", None, "✈️"),
    ("love", [("📱", L), ("✨", R)], "{n} yangi telefon xohlayapti", None, "📱"),
    ("love", [("🍰", L), ("🍩", R)], "{n} shirinlik yegisi kelyapti", None, "🍰"),
    ("sleepy", [("🏖️", L), ("☀️", R)], "{n} dam olishni xohlayapti", None, "🏖️"),
    ("shy", [("📍", L), ("❤️", R)], "{n} siz bilan uchrashmoqchi", None, "📍"),
    ("plead", [("🙏", L), ("💭", R)], "{n} yordam so'ramoqchi", None, "🙏"),
    ("wink", [("📝", L), ("🚀", R)], "{n} katta rejalar tuzmoqda", None, "🚀"),
    ("bored", [("⏳", L), ("❓", R)], "{n} nimanidir kutmoqda", None, "⏳"),
]
assert len(STICKERS) == 40


def _emoji_img(e):
    key = "-".join(f"{ord(ch):x}" for ch in e if ord(ch) != 0xFE0F)
    return asset(f"assets/emoji/{key}.png")


def _caption_block(img, text, name, top, bottom):
    d = ImageDraw.Draw(img)
    toks = {t.lower() for t in name.split() if t}
    max_w = 930
    words = text.split(" ")
    for size in range(96, 40, -4):
        font = load_font(size)
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if d.textlength(trial, font=font) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        lh = int(size * 1.18)
        if len(lines) <= 3 and lh * len(lines) <= (bottom - top):
            break
    total = lh * len(lines)
    y = top + ((bottom - top) - total) / 2 + lh / 2
    for line in lines:
        parts = line.split(" ")
        space = d.textlength(" ", font=font)
        widths = [d.textlength(p, font=font) for p in parts]
        x = 512 - (sum(widths) + space * (len(parts) - 1)) / 2
        for p, w in zip(parts, widths):
            hit = any(p.lower().startswith(t) for t in toks)
            d.text((x, y), p, font=font, anchor="lm", fill=YELLOW if hit else WHITE,
                   stroke_width=9, stroke_fill=NAVY)
            x += w + space
        y += lh


def _sticker_outline(img, radius=13):
    a = img.split()[3]
    small = a.resize((512, 512), Image.BILINEAR).filter(ImageFilter.MaxFilter(radius | 1))
    big = small.resize((S, S), Image.BILINEAR).point(lambda v: 255 if v > 100 else 0)
    big = big.filter(ImageFilter.GaussianBlur(1.2))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(Image.new("RGBA", (S, S), (255, 255, 255, 255)), (0, 0), big)
    out.alpha_composite(img)
    return out


def make_sticker(cfg, name, idx, size=512):
    emo, props, text, glasses_override, emoji = STICKERS[idx]
    cc = dict(cfg)
    if glasses_override and not cc.get("glasses"):
        cc["glasses"] = glasses_override
    bust = render_bust(cc, emo)
    sc = 0.74
    bw = int(S * sc)
    bust = bust.resize((bw, bw), Image.LANCZOS)
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    canvas.alpha_composite(bust, ((S - bw) // 2, 14))
    for e, pos in props:
        pim = _emoji_img(e)
        w0, h0 = pim.size
        target = 250
        k = target / max(w0, h0)
        pim = pim.resize((int(w0 * k), int(h0 * k)), Image.LANCZOS)
        x, y = POS[pos]
        canvas.alpha_composite(pim, (x + (target - pim.size[0]) // 2, y + (target - pim.size[1]) // 2))
    # tagida yumshoq oq tayanch (izoh o'qilishi uchun)
    _caption_block(canvas, text.format(n=name), name, 722, 1000)
    canvas = _sticker_outline(canvas)
    return canvas.resize((size, size), Image.LANCZOS), emoji


def sticker_sheet(items, cols=8, cell=160):
    rows = (len(items) + cols - 1) // cols
    sh = Image.new("RGB", (cols * cell, rows * cell), (232, 240, 250))
    for i, im in enumerate(items):
        t = im.resize((cell - 6, cell - 6), Image.LANCZOS)
        sh.paste(t, ((i % cols) * cell + 3, (i // cols) * cell + 3), t)
    return sh


# ---------------------------------------------------------------- chiqarish
def to_webp(img, limit=500 * 1024):
    for q in (92, 82, 72, 60, 45):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=q)
        if buf.tell() <= limit:
            break
    return buf.getvalue()


def to_png(img):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def to_jpeg(img, q=88):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=q)
    return buf.getvalue()
