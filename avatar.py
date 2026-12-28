"""Odam qiyofasini sozlamalar bo'yicha chizadigan modul (Pillow)."""
import io
import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = 1024  # ichki o'lcham; oxirida kichraytiriladi (silliq chiziqlar uchun)
INK = (45, 35, 35, 255)
WHITE = (255, 255, 255, 255)
TEAR = (110, 185, 255, 255)
MOUTH = (110, 25, 40, 255)
TONGUE = (240, 110, 130, 255)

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

# (kalit, emoji, izoh shabloni)
EMOTIONS = [
    ("happy", "😀", "{n} xursand bo'ldi"),
    ("laugh", "😂", "{n} qotib-qotib kuldi"),
    ("love", "😍", "{n} sevib qoldi"),
    ("sad", "😔", "{n} hafa bo'ldi"),
    ("cry", "😭", "{n} yig'lab yubordi"),
    ("angry", "😡", "{n} jahli chiqdi"),
    ("surprise", "😮", "{n} hayron bo'ldi"),
    ("sleepy", "😴", "{n} uxlagisi keldi"),
    ("wink", "😉", "{n} ko'z qisdi"),
    ("shy", "😊", "{n} uyalib ketdi"),
    ("scared", "😱", "{n} qo'rqib ketdi"),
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


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def load_font(size):
    paths = [
        os.path.join(HERE, "font.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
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


def _open_eye(d, x, y, w, h, ir, pr, col, dx=0, dy=0):
    d.ellipse((x - w, y - h, x + w, y + h), fill=WHITE, outline=INK, width=6)
    d.ellipse((x - ir + dx, y - ir + dy, x + ir + dx, y + ir + dy), fill=col)
    d.ellipse((x - pr + dx, y - pr + dy, x + pr + dx, y + pr + dy), fill=(15, 15, 20, 255))
    d.ellipse((x + 6 + dx, y - 20 + dy, x + 20 + dx, y - 6 + dy), fill=WHITE)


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
}


def _caption(img, text):
    """Pastki qismga oq lenta va izoh yozadi."""
    d = ImageDraw.Draw(img)
    text = text.strip()
    max_w = 880
    lines, font = [text], None
    for size in range(104, 55, -4):
        font = load_font(size)
        if d.textlength(text, font=font) <= max_w:
            break
    else:
        words = text.split(" ")
        half = max(1, len(words) // 2)
        lines = [" ".join(words[:half]), " ".join(words[half:])]
        for size in range(92, 40, -4):
            font = load_font(size)
            if max(d.textlength(t, font=font) for t in lines) <= max_w:
                break

    if len(lines) == 2:
        # ikki qatorli izoh uchun qiyofani kichraytirib, tepaga olamiz
        corner = img.getpixel((0, 0))
        small = img.resize((820, 820), Image.LANCZOS)
        img = Image.new("RGBA", (S, S), corner)
        img.paste(small, (102, 0), small)
        d = ImageDraw.Draw(img)

    line_h = int(font.size * 1.2)
    height = line_h * len(lines) + 56
    top = 1000 - height
    d.rounded_rectangle((44, top, 980, 1000), radius=54, fill=(255, 255, 255, 255), outline=INK, width=8)
    cy = top + 28 + line_h / 2
    for t in lines:
        d.text((512, cy), t, font=font, fill=INK, anchor="mm")
        cy += line_h
    return img


def render(cfg, emo="happy", bg=None, size=512, caption=None):
    c = {**DEFAULT_CFG, **cfg}
    skin = SKIN[c["skin"]]
    skin_d = shade(skin, 0.86)
    face = skin
    if emo == "angry":
        face = mix(skin, (225, 80, 70), 0.38)
    elif emo == "scared":
        face = mix(skin, (205, 225, 235), 0.45)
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
    d.ellipse((215, 440, 295, 560), fill=face)
    d.ellipse((729, 440, 809, 560), fill=face)
    d.ellipse((237, 200, 787, 780), fill=face)

    # burun
    d.arc((482, 545, 542, 585), 20, 160, fill=shade(face, 0.86), width=8)

    # soqol (og'iz atrofi teri rangida qoladi)
    if acc == "beard":
        _paint(img, hair, ImageChops.multiply(_head_mask(8), _poly_mask(BEARD_PTS)))
        d.ellipse((440, 598, 584, 702), fill=face)

    # ko'zlar
    lx, rx, ey = 410, 614, 500
    if emo == "laugh":
        for x in (lx, rx):
            d.arc((x - 52, ey - 30, x + 52, ey + 50), 200, 340, fill=INK, width=18)
    elif emo == "love":
        for x in (lx, rx):
            _heart(d, x, ey, 32, (230, 50, 90, 255))
    elif emo == "cry":
        _line(d, (365, 462), (445, 500), 16, INK)
        _line(d, (445, 500), (365, 538), 16, INK)
        _line(d, (659, 462), (579, 500), 16, INK)
        _line(d, (579, 500), (659, 538), 16, INK)
    elif emo == "sleepy":
        for x in (lx, rx):
            d.arc((x - 50, ey - 40, x + 50, ey + 30), 20, 160, fill=INK, width=16)
    elif emo == "wink":
        d.arc((lx - 52, ey - 30, lx + 52, ey + 50), 200, 340, fill=INK, width=18)
        _open_eye(d, rx, ey, 46, 54, 32, 14, eye)
    elif emo == "sad":
        for x in (lx, rx):
            _open_eye(d, x, ey, 48, 56, 38, 12, eye, dy=10)
            d.ellipse((x - 22, ey - 2, x - 8, ey + 12), fill=WHITE)
            d.arc((x - 48, ey - 56, x + 48, ey + 10), 200, 340, fill=INK, width=14)
    elif emo == "angry":
        for x in (lx, rx):
            _open_eye(d, x, ey + 8, 46, 32, 28, 13, eye)
    elif emo == "surprise":
        for x in (lx, rx):
            _open_eye(d, x, ey, 60, 70, 30, 10, eye)
    elif emo == "shy":
        for x in (lx, rx):
            _open_eye(d, x, ey, 46, 54, 30, 13, eye, dx=-14, dy=16)
    elif emo == "scared":
        for x in (lx, rx):
            _open_eye(d, x, ey, 64, 76, 26, 8, eye)
    else:  # happy
        for x in (lx, rx):
            _open_eye(d, x, ey, 46, 54, 32, 14, eye)

    # qoshlar
    brow = shade(hair, 0.7) + (255,)
    bw = 22 if emo == "angry" else 16
    for x1, y1, x2, y2 in BROWS[emo]:
        _line(d, (x1, y1), (x2, y2), bw, brow)

    # yig'lash: ikki oqim ko'z yosh
    if emo == "cry":
        for x, sgn in ((lx, -1), (rx, 1)):
            _line(d, (x + sgn * 10, 548), (x + sgn * 38, 740), 34, TEAR)
            _drop(d, x + sgn * 44, 770, 26)

    # og'iz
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

    # yonoq qizarishi
    if emo in ("love", "shy", "laugh", "wink"):
        big = 46 if emo == "shy" else 38
        for x in (350, 674):
            d.ellipse((x - big, 565, x + big, 612), fill=(245, 150, 160, 255))
    if emo == "shy":
        for x in (330, 690):
            for k in range(3):
                d.line([(x - 30 + k * 26, 580), (x - 10 + k * 26, 600)], fill=(220, 70, 100, 255), width=6)

    if acc == "mustache":
        d.ellipse((428, 580, 516, 630), fill=hair)
        d.ellipse((508, 580, 596, 630), fill=hair)

    # old soch
    if style in ("short", "curly", "spiky", "bun"):
        _paint(img, hair, ImageChops.multiply(_head_mask(12), _poly_mask(CAP_PTS)))
    if style == "long":
        _paint(img, hair, ImageChops.multiply(_head_mask(12), _poly_mask(LONG_PTS)))
    if style == "curly":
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
            d.arc((x - 62, ey - 36, x - 12, ey + 4), 200, 270, fill=WHITE, width=8)
        _line(d, (492, ey - 15), (532, ey - 15), 14, INK)
        _line(d, (328, ey - 10), (245, ey - 30), 12, INK)
        _line(d, (696, ey - 10), (779, ey - 30), 12, INK)
    elif acc == "cap":
        brim = shade(shirt, 0.75)
        d.pieslice((222, 120, 802, 640), 180, 360, fill=shirt)
        d.ellipse((262, 350, 762, 430), fill=brim)
        d.ellipse((492, 128, 532, 168), fill=brim)

    # kayfiyat belgilari (bosh atrofida)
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
    elif emo == "sleepy":
        f1, f2 = load_font(110), load_font(78)
        d.text((835, 175), "Z", font=f1, fill=(80, 110, 220, 255), anchor="mm", stroke_width=6, stroke_fill=WHITE)
        d.text((920, 85), "z", font=f2, fill=(80, 110, 220, 255), anchor="mm", stroke_width=5, stroke_fill=WHITE)
    elif emo == "scared":
        _drop(d, 720, 330, 40)
        _drop(d, 300, 400, 30)
    elif emo == "surprise":
        for ang in (-70, -90, -110):
            r1, r2 = 330, 400
            cx, cy = 512, 450
            d.line(
                [(cx + r1 * math.cos(math.radians(ang)), cy + r1 * math.sin(math.radians(ang))),
                 (cx + r2 * math.cos(math.radians(ang)), cy + r2 * math.sin(math.radians(ang)))],
                fill=INK, width=14,
            )

    if caption:
        img = _caption(img, caption)

    return img.resize((size, size), Image.LANCZOS)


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
