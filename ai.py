"""Cloudflare Workers AI (bepul kunlik limit) orqali AI stikerlar. Sozlanmagan bo'lsa ishlatilmaydi."""
import base64
import io
import json
import logging
import os
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import avatar

log = logging.getLogger("emoji-bot")

ACC = os.environ.get("CF_ACCOUNT_ID", "").strip()
TOK = os.environ.get("CF_API_TOKEN", "").strip()
MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
NEURONS_PER_CALL = 130      # ~104 (chiqish) + 21 (kirish) + zaxira
DAILY_LIMIT = 9300          # bepul limit 10 000 / kun
_state = {"day": None, "used": 0}

STYLE = (
    "cute chibi cartoon sticker style, big head, expressive face, thick white sticker outline, "
    "vivid colors, clean glossy vector look"
)

SCENES = [
    # 1-10
    "walking confidently on a red carpet, waving hello, sparkles around",
    "holding a smartphone and smiling, green online dot and wifi icon",
    "arms raised celebrating on a stage with spotlights and confetti, laughing",
    "wearing round glasses, one finger raised having an idea, lightbulb and an open book",
    "holding a microphone, starting to speak, speech bubbles",
    "hand beside mouth whispering a secret, small speech bubble with a music note",
    "bored with half-closed eyes, looking at a phone with seen checkmarks, question marks",
    "looking fresh and stylish, pointing at self, rainbow sparkles around",
    "rolling up a sleeve with a determined smirk, ready to start, small energy lines",
    "wearing black sunglasses, big thumbs up, small golden shield",
    # 11-20
    "puppy eyes, missing someone, hugging a red heart",
    "looking through a magnifying glass, searching, curious",
    "sitting and waiting impatiently with a clock and an hourglass",
    "offended, arms crossed, looking away, cracked heart",
    "smiling with a hand on the chest, trusting, handshake icon",
    "talking happily on the phone, speech bubble",
    "dreamy, remembering, thought bubble with a heart",
    "waving hello with one hand and holding a letter envelope",
    "waiting for a message, looking sadly at a phone, envelope with notification",
    "hand on heart, loving eyes, floating hearts, pushpin",
    # 21-30
    "sad, hugging knees, broken heart above",
    "angry, clenched fist, flames and an anger mark",
    "tired, yawning and covering mouth, low battery icon",
    "working on a laptop, wearing sunglasses, briefcase",
    "reading a book with a stack of books, lightbulb",
    "happily eating a burger with a drink",
    "sleeping on a pillow under a blanket, zzz",
    "relaxing leaning back with hands behind head, coffee cup",
    "walking with a backpack in the city, small red car",
    "very happy, thumbs up, stars and music notes",
    # 31-40
    "worried, holding a piggy bank, money and coins flying around",
    "excited with hands on cheeks looking at a big gift box",
    "traveling with a suitcase and backpack, airplane, globe and map",
    "happily holding a new smartphone, other hand in a prayer pose",
    "dreaming of sweets: cupcakes, candy and lollipop, licking lips",
    "relaxing in a lounge chair, thought bubble with a beach hammock and palm tree",
    "friendly, holding a coffee cup, waving, speech bubble",
    "begging for help with praying hands, worried, question mark",
    "pointing at a whiteboard with growth charts and a rocket, thinking",
    "sitting on a bench waiting, stopwatch and hourglass",
]


def enabled():
    return bool(ACC and TOK)


def budget_ok(calls=4):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if _state["day"] != day:
        _state["day"], _state["used"] = day, 0
    return _state["used"] + calls * NEURONS_PER_CALL <= DAILY_LIMIT


def _spend(calls=1):
    _state["used"] += calls * NEURONS_PER_CALL


def _multipart(fields, files):
    boundary = "----b" + uuid.uuid4().hex
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    for k, (fname, data, ctype) in files.items():
        out.write(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fname}\"\r\n"
            f"Content-Type: {ctype}\r\n\r\n".encode()
        )
        out.write(data)
        out.write(b"\r\n")
    out.write(f"--{boundary}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={boundary}"


def _jpeg(img, maxside=496):
    im = img.convert("RGB")
    im.thumbnail((maxside, maxside), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def _call(prompt, images, size=1024):
    files = {f"input_image_{i}": (f"ref{i}.jpg", _jpeg(im), "image/jpeg") for i, im in enumerate(images[:4])}
    body, ctype = _multipart({"prompt": prompt, "width": str(size), "height": str(size)}, files)
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACC}/ai/run/{MODEL}"
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Authorization", f"Bearer {TOK}")
    req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            raw, ct = r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Cloudflare {e.code}: {e.read()[:300]!r}")
    _spend(1)
    if ct.startswith("image/"):
        return Image.open(io.BytesIO(raw)).convert("RGB")
    data = json.loads(raw)
    res = data.get("result", data)
    b64 = res.get("image") if isinstance(res, dict) else res
    if not b64:
        raise RuntimeError(f"Javobda rasm yo'q: {str(data)[:300]}")
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def make_prompt(k):
    scenes = SCENES[k * 10:(k + 1) * 10]
    lines = "\n".join(f"{i + 1}) {s}" for i, s in enumerate(scenes))
    return (
        "Image 0 is the full character design, image 1 is a close-up of the same character, "
        "image 2 is the art style reference sheet. "
        "Draw a sticker sheet with exactly 10 separate stickers in a grid of 5 columns and 2 rows "
        "on a pure white background with wide white gaps between stickers. "
        "Every sticker shows the exact same character as in images 0 and 1 (same hairstyle, hair color, "
        "skin tone, eye color, accessories and outfit), drawn in the same art style as image 2, "
        f"{STYLE}. Upper body, character fills most of its cell. "
        "Do NOT write any text, letters or numbers anywhere. "
        "Scenes in reading order (left to right, top row first):\n" + lines
    )


def generate_sheet(cfg, k):
    look = avatar.render_look(cfg)
    bust = avatar.render_bust(cfg, "happy").crop((100, 60, 924, 884))
    bg = Image.new("RGB", bust.size, (255, 255, 255))
    bg.paste(bust, (0, 0), bust)
    style = avatar.asset(f"style/s{k + 1}.png")
    last = None
    for attempt in range(2):
        try:
            return _call(make_prompt(k), [look, bg, style])
        except Exception as e:  # noqa
            last = e
            log.warning("AI urinish %s xato: %s", attempt + 1, e)
            time.sleep(2)
    raise last


def cut_stickers(sheet, cols=5, rows=2):
    """Varaqni 10 ta stikerga bo'ladi, oq fonni shaffof qiladi."""
    W, H = sheet.size
    cw, ch = W // cols, H // rows
    out = []
    for r in range(rows):
        for c in range(cols):
            cell = sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)).convert("RGB")
            marker = (255, 0, 255)
            work = cell.copy()
            for pt in ((0, 0), (cw - 1, 0), (0, ch - 1), (cw - 1, ch - 1), (cw // 2, 0), (cw // 2, ch - 1)):
                px = work.getpixel(pt)
                if sum(px) > 640:  # och rang (oq fon)
                    ImageDraw.floodfill(work, pt, marker, thresh=26)
            diff = ImageChops.difference(work, Image.new("RGB", work.size, marker)).convert("L")
            mask = diff.point(lambda v: 255 if v > 3 else 0).filter(ImageFilter.GaussianBlur(1.0))
            rgba = cell.convert("RGBA")
            rgba.putalpha(mask)
            bb = mask.point(lambda v: 255 if v > 60 else 0).getbbox()
            if bb:
                rgba = rgba.crop(bb)
            out.append(rgba)
    return out


def compose(cut, text, name, size=512):
    """Kesilgan AI rasmini izoh va oq kontur bilan stiker qiladi."""
    S = avatar.S
    box_w, box_h = 920, 700
    k = min(box_w / cut.size[0], box_h / cut.size[1])
    im = cut.resize((max(1, int(cut.size[0] * k)), max(1, int(cut.size[1] * k))), Image.LANCZOS)
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    canvas.alpha_composite(im, ((S - im.size[0]) // 2, 20 + (box_h - im.size[1]) // 2))
    avatar._caption_block(canvas, text.format(n=name), name, 722, 1000)
    canvas = avatar._sticker_outline(canvas)
    return canvas.resize((size, size), Image.LANCZOS)
