"""Odam qiyofasini sozlamalar bo'yicha chizadigan modul (Pillow)."""
import io

from PIL import Image, ImageChops, ImageDraw

S = 1024  # ichki o'lcham; oxirida kichraytiriladi (silliq chiziqlar uchun)
INK = (45, 35, 35, 255)

SKIN = {
    "0": (255, 224, 196),
    "1": (240, 194, 142),
    "2": (217, 160, 102),
    "3": (168, 107, 60),
    "4": (107, 66, 38),
}
HAIR = {
    "black": (28, 28, 32),
    "brown": (90, 56, 37),
    "blonde": (224, 184, 76),
    "red": (181, 68, 42),
    "gray": (184, 184, 190),
    "blue": (59, 111, 212),
}
EYE = {
    "dark": (50, 40, 40),
    "brown": (120, 72, 38),
    "blue": (70, 130, 210),
    "green": (70, 150, 90),
}
SHIRT = {
    "red": (214, 69, 58),
    "blue": (52, 110, 210),
    "green": (58, 150, 100),
    "yellow": (240, 190, 50),
    "black": (45, 45, 52),
    "purple": (130, 80, 190),
}

EMOTIONS = [
    ("happy", "😀"),
    ("laugh", "😂"),
    ("love", "😍"),
    ("sad", "😢"),
    ("angry", "😡"),
    ("surprise", "😮"),
]

DEFAULT_CFG = {
    "skin": "1",
    "hair": "short",
    "hcolor": "brown",
    "eyes": "dark",
    "acc": "none",
    "shirt": "blue",
}

CAP_PTS = [(0, 0), (1024, 0), (1024, 470), (786, 470), (700, 385), (512, 340), (324, 385), (238, 470), (0, 470)]
LONG_PTS = [(0, 0), (1024, 0), (1024, 580), (790, 580), (706, 430), (512, 375), (318, 430), (234, 580), (0, 580)]
BEARD_PTS = [(0, 1024), (1024, 1024), (1024, 540), (785, 540), (715, 625), (512, 585), (309, 625), (239, 540), (0, 540)]


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def _head_mask(grow=0):
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).ellipse((237 - grow, 200 - grow, 787 + grow, 780 + grow), fill=255)
    return m


def _poly_mask(pts):
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m


def _paint(img, color, mask):
    img.paste(Image.new("RGBA", (S, S), tuple(color) + (255,)), (0, 0), mask)


def _line(d, p1, p2, w, col):
    d.line([p1, p2], fill=col, width=w)
    r = w // 2
    for x, y in (p1, p2):
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def _heart(d, cx, cy, r, col):
    d.ellipse((cx - r * 1.8, cy - r * 1.3, cx, cy + r * 0.5), fill=col)
    d.ellipse((cx, cy - r * 1.3, cx + r * 1.8, cy + r * 0.5), fill=col)
    d.polygon([(cx - r * 1.75, cy - r * 0.15), (cx + r * 1.75, cy - r * 0.15), (cx, cy + r * 1.9)], fill=col)


def render(cfg, emo="happy", bg=None, size=512):
    c = {**DEFAULT_CFG, **cfg}
    skin = SKIN[c["skin"]]
    skin_d = shade(skin, 0.86)
    hair = HAIR[c["hcolor"]]
    eye = EYE[c["eyes"]]
    shirt = SHIRT[c["shirt"]]
    style, acc = c["hair"], c["acc"]

    img = Image.new("RGBA", (S, S), (tuple(bg) + (255,)) if bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # orqa soch / turmak
    if style == "long":
        d.rounded_rectangle((215, 260, 809, 900), radius=260, fill=hair)
    if style == "bun":
        d.ellipse((412, 60, 612, 260), fill=hair)

    # yelka, bo'yin, quloq, bosh
    d.ellipse((150, 820, 874, 1400), fill=shirt)
    d.rectangle((432, 700, 592, 860), fill=skin_d)
    d.ellipse((215, 440, 295, 560), fill=skin)
    d.ellipse((729, 440, 809, 560), fill=skin)
    d.ellipse((237, 200, 787, 780), fill=skin)

    # burun
    d.arc((482, 545, 542, 585), 20, 160, fill=skin_d, width=8)

    # soqol (og'iz atrofi teri rangida qoladi)
    if acc == "beard":
        _paint(img, hair, ImageChops.multiply(_head_mask(8), _poly_mask(BEARD_PTS)))
        d.ellipse((440, 598, 584, 702), fill=skin)

    # ko'zlar
    lx, rx, ey = 410, 614, 500
    if emo == "laugh":
        for x in (lx, rx):
            d.arc((x - 52, ey - 30, x + 52, ey + 50), 200, 340, fill=INK, width=16)
    elif emo == "love":
        for x in (lx, rx):
            _heart(d, x, ey, 30, (230, 50, 90, 255))
    else:
        w, h = (58, 68) if emo == "surprise" else (46, 54)
        for x in (lx, rx):
            d.ellipse((x - w, ey - h, x + w, ey + h), fill=(255, 255, 255, 255), outline=INK, width=6)
            ir = 32 if emo != "surprise" else 36
            d.ellipse((x - ir, ey - ir, x + ir, ey + ir), fill=eye)
            d.ellipse((x - 15, ey - 15, x + 15, ey + 15), fill=(15, 15, 20, 255))
            d.ellipse((x + 6, ey - 20, x + 20, ey - 6), fill=(255, 255, 255, 255))

    # qoshlar
    brow = shade(hair, 0.7) + (255,)
    brows = {
        "sad": ((355, 430, 465, 405), (559, 405, 669, 430)),
        "angry": ((355, 405, 465, 435), (559, 435, 669, 405)),
        "surprise": ((355, 380, 465, 375), (559, 375, 669, 380)),
    }.get(emo, ((355, 415, 465, 410), (559, 410, 669, 415)))
    for x1, y1, x2, y2 in brows:
        _line(d, (x1, y1), (x2, y2), 16, brow)

    # og'iz
    if emo in ("happy", "love"):
        d.arc((412, 560, 612, 700), 20, 160, fill=INK, width=16)
    elif emo == "laugh":
        d.pieslice((412, 560, 612, 760), 0, 180, fill=(110, 25, 40, 255))
        d.ellipse((472, 705, 552, 752), fill=(240, 110, 130, 255))
        d.rectangle((428, 660, 596, 684), fill=(255, 255, 255, 255))
    elif emo == "sad":
        d.arc((432, 650, 592, 740), 200, 340, fill=INK, width=16)
        d.ellipse((368, 560, 412, 622), fill=(120, 190, 255, 255))
    elif emo == "angry":
        d.arc((442, 660, 582, 730), 200, 340, fill=INK, width=16)
    elif emo == "surprise":
        d.ellipse((477, 610, 547, 705), fill=(110, 25, 40, 255), outline=INK, width=8)

    if emo == "love":
        for x in (350, 674):
            d.ellipse((x - 38, 565, x + 38, 610), fill=(245, 150, 160, 255))

    if acc == "mustache":
        d.ellipse((428, 580, 516, 630), fill=hair)
        d.ellipse((508, 580, 596, 630), fill=hair)

    # old soch
    if style in ("short", "curly", "spiky", "bun"):
        _paint(img, hair, ImageChops.multiply(_head_mask(12), _poly_mask(CAP_PTS)))
    if style == "long":
        _paint(img, hair, ImageChops.multiply(_head_mask(12), _poly_mask(LONG_PTS)))
    if style == "curly":
        import math

        for a in range(185, 360, 14):
            x = 512 + 300 * math.cos(math.radians(a))
            y = 430 + 270 * math.sin(math.radians(a))
            d.ellipse((x - 62, y - 62, x + 62, y + 62), fill=hair)
    if style == "spiky":
        for ax, ay in ((265, 215), (345, 165), (430, 125), (512, 105), (594, 125), (679, 165), (759, 215)):
            d.polygon([(ax - 55, 330), (ax, ay), (ax + 55, 330)], fill=hair)

    # aksessuarlar
    if acc == "glasses":
        for x in (lx, rx):
            d.ellipse((x - 80, ey - 80, x + 80, ey + 80), outline=INK, width=14)
        _line(d, (490, ey - 5), (534, ey - 5), 14, INK)
        _line(d, (330, ey - 10), (245, ey - 30), 12, INK)
        _line(d, (694, ey - 10), (779, ey - 30), 12, INK)
    elif acc == "sun":
        for x in (lx, rx):
            d.rounded_rectangle((x - 82, ey - 52, x + 82, ey + 62), radius=44, fill=(25, 25, 30, 255))
            d.arc((x - 62, ey - 36, x - 12, ey + 4), 200, 270, fill=(255, 255, 255, 255), width=8)
        _line(d, (492, ey - 15), (532, ey - 15), 14, INK)
        _line(d, (328, ey - 10), (245, ey - 30), 12, INK)
        _line(d, (696, ey - 10), (779, ey - 30), 12, INK)
    elif acc == "cap":
        brim = shade(shirt, 0.75)
        d.pieslice((222, 120, 802, 640), 180, 360, fill=shirt)
        d.ellipse((262, 350, 762, 430), fill=brim)
        d.ellipse((492, 128, 532, 168), fill=brim)

    out = img.resize((size, size), Image.LANCZOS)
    return out


def to_webp(img, limit=500 * 1024):
    for q in (95, 85, 75, 60, 45):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=q)
        if buf.tell() <= limit:
            break
    return buf.getvalue()


def to_png(img):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return buf.getvalue()
