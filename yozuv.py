"""Animatsiyali yozuv stikerlari (/yozuv) va RTZ emojilari (/rtz)."""
import asyncio
import logging
import math
import os
import random
import shutil
import subprocess
import tempfile
import zipfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "yozuv.otf")
log = logging.getLogger("yozuv")
FPS, N = 30, 60          # 2 soniya
MAX_LEN = 28

# kalit: (tugma, yuqori rang, pastki rang, soya rangi, stiker emojisi)
COLORS = {
    "havo": ("🩵 Havorang", (178, 246, 255), (98, 214, 250), (18, 62, 128), "❄️"),
    "oltin": ("💛 Oltin", (255, 238, 150), (255, 176, 30), (110, 48, 0), "⭐"),
    "qizil": ("❤️ Qizil", (255, 150, 160), (240, 32, 72), (92, 0, 28), "❤️"),
    "pushti": ("🩷 Pushti", (255, 208, 236), (255, 105, 185), (120, 12, 84), "🌸"),
    "yashil": ("💚 Yashil", (205, 255, 170), (62, 200, 90), (8, 78, 40), "🍀"),
    "binafsha": ("💜 Binafsha", (226, 196, 255), (152, 92, 250), (52, 14, 112), "🔮"),
    "oq": ("🤍 Oq", (255, 255, 255), (214, 226, 244), (36, 48, 78), "🤍"),
    "kok": ("💙 Ko'k", (150, 200, 255), (40, 110, 245), (8, 26, 92), "💙"),
}


# ---------------------------------------------------------------- chizish
def ffmpeg_path():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        p = shutil.which("ffmpeg")
        if not p:
            raise RuntimeError("ffmpeg topilmadi: requirements.txt ga imageio-ffmpeg qo'shing")
        return p


def clean(text):
    for a in "ʻʼ`´‘’":
        text = text.replace(a, "'")
    return " ".join(text.split())


def bad_chars(text):
    return sorted({c for c in text if not (32 <= ord(c) < 127)})


def split_lines(text):
    if len(text) <= 11 or " " not in text:
        return [text]
    cuts = [i for i, c in enumerate(text) if c == " "]
    i = min(cuts, key=lambda k: abs(k - len(text) / 2))
    return [text[:i], text[i + 1:]]


def _star(im, x, y, r, rot):
    if r < 2:
        return
    pts = []
    for k in range(8):
        q = r if k % 2 == 0 else r * 0.18
        pts.append((x + q * math.sin(k * math.pi / 4 + rot), y - q * math.cos(k * math.pi / 4 + rot)))
    ImageDraw.Draw(im).polygon(pts, fill=(255, 255, 255, 255))


def _layout(lines, fs):
    f = ImageFont.truetype(FONT, fs)
    st = max(1, round(fs * 0.028))
    lh = fs * 0.86
    width = max(f.getlength(l) + len(l) * st * 0.35 for l in lines)
    m = int(fs * 0.35)
    size = (int(width) + 2 * m, int(lh * len(lines)) + 2 * m)
    glyphs = []
    for j, l in enumerate(lines):
        x0 = (size[0] - f.getlength(l) - len(l) * st * 0.35) / 2
        for i, ch in enumerate(l):
            if ch == " ":
                continue
            mask = Image.new("L", size)
            ImageDraw.Draw(mask).text((x0 + f.getlength(l[:i]) + i * st * 0.35, m + lh * j + lh * 0.86), ch,
                                      font=f, fill=255, anchor="ls", stroke_width=st)
            if mask.getbbox():
                glyphs.append((mask, i + 3 * j))
    allm = Image.new("L", size)
    for g, _ in glyphs:
        allm = ImageChops.lighter(allm, g)
    return glyphs, allm.getbbox()


def frames(text, color):
    """512 px kenglikdagi RGBA kadrlarni birma-bir beradi."""
    _, top, bot, dark, _ = COLORS[color]
    lines = split_lines(text)
    PL, PT, PR, PB = 10, 20, 20, 24           # soya va sakrash uchun joy
    b = _layout(lines, 100)[1]
    fs = max(12, int(100 * min((512 - PL - PR) / (b[2] - b[0]), (512 - PT - PB) / (b[3] - b[1]))) - 1)
    glyphs, b = _layout(lines, fs)
    W = 512
    H = min(512, (b[3] - b[1] + PT + PB + 1) // 2 * 2)
    ox, oy = (W - PL - PR - (b[2] - b[0])) // 2 + PL - b[0], PT - b[1]
    depth = max(3, min(10, round(fs * 0.05)))

    parts = []
    for g, order in glyphs:
        bb = g.getbbox()
        c = Image.new("L", (bb[2] - bb[0] + depth + 6, bb[3] - bb[1] + depth + 6))
        c.paste(g.crop(bb), (3, 3))
        ex = c
        for k in range(1, depth + 1):
            ex = ImageChops.lighter(ex, ImageChops.offset(c, int(k * 0.7), k))
        parts.append((c, ex.filter(ImageFilter.MaxFilter(5)), bb[0] + ox - 3, bb[1] + oy - 3, order))
    last = max(p[4] for p in parts) + 1

    grad = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / H
        grad.putpixel((0, y), tuple(int(a * (1 - t) + c * t) for a, c in zip(top, bot)))
    grad = grad.resize((W, H))
    white = Image.new("RGB", (W, H), (255, 255, 255))
    band = Image.new("L", (W * 3, H))
    ImageDraw.Draw(band).polygon([(W * 1.5 - 30, 0), (W * 1.5 + 30, 0), (W * 1.5 + 30 - H / 2, H), (W * 1.5 - 30 - H / 2, H)], fill=200)
    band = band.filter(ImageFilter.GaussianBlur(14))

    rnd = random.Random(text)
    pts = []
    while len(pts) < 9:
        c, _, x, y, _ = rnd.choice(parts)
        px, py = rnd.randrange(c.width), rnd.randrange(c.height)
        if c.getpixel((px, py)) > 200:
            pts.append((x + px, y + py, rnd.random(), rnd.uniform(9, 18)))

    def merge(dst, m, x, y):
        box = (x, y, x + m.width, y + m.height)
        dst.paste(ImageChops.lighter(dst.crop(box), m), (x, y))

    for n in range(N):
        t = n / N
        face, back = Image.new("L", (W, H)), Image.new("L", (W, H))
        for c, ex, x, y, order in parts:
            d = t * 1.25 - order / last * 0.6
            up = round(14 * math.sin(math.pi * d / 0.3)) if 0 < d < 0.3 else 0
            merge(back, ex, x, y - up)
            merge(face, c, x, y - up)
        im = Image.new("RGBA", (W, H), dark + (0,))
        im.putalpha(back)
        shift = int(W * 1.5 - (-0.25 + 1.75 * ((t - 0.45) % 1)) * W)
        lit = band.crop((shift, 0, shift + W, H))
        edge = ImageChops.subtract(face, ImageChops.offset(face, 1, 2)).point(lambda v: v * 6 // 10)
        col = Image.composite(white, grad, ImageChops.lighter(lit, edge))
        im.alpha_composite(Image.merge("RGBA", (*col.split(), face)))
        for x, y, ph, r in pts:
            v = (t + ph) % 1
            if v < 0.4:
                _star(im, x, y, r * math.sin(math.pi * v / 0.4), v * 1.5)
        yield im


def make_webm(text, color, limit=250_000):
    """Tayyor .webm (VP9, shaffof fon) baytlarini qaytaradi."""
    exe = ffmpeg_path()
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "s.raw")         # xotirani tejash uchun diskka
        with open(src, "wb") as f:
            for im in frames(text, color):
                w, h = im.size
                f.write(im.tobytes())
        out = os.path.join(d, "s.webm")
        for crf in (30, 42, 54):
            subprocess.run(
                [exe, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(FPS),
                 "-i", src, "-an", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", str(crf), "-b:v", "0",
                 "-deadline", "good", "-cpu-used", "5", "-threads", "1", "-auto-alt-ref", "0", out],
                check=True, capture_output=True, timeout=600)
            with open(out, "rb") as f:
                data = f.read()
            if len(data) <= limit:
                break
    return data


# ---------------------------------------------------------------- Telegram
KW = dict(read_timeout=120, write_timeout=120, connect_timeout=30, pool_timeout=30)


async def _put(bot, user_id, name, title, item, **extra):
    """To'plamga qo'shadi, to'plam bo'lmasa yaratadi."""
    from telegram.error import BadRequest
    try:
        await bot.add_sticker_to_set(user_id=user_id, name=name, sticker=item, **KW)
    except BadRequest as e:
        if "stickerset_invalid" not in str(e).lower():
            raise
        await bot.create_new_sticker_set(user_id=user_id, name=name, title=title, stickers=[item], **extra, **KW)


def register(app):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup, InputSticker
    from telegram.constants import StickerFormat, StickerType
    from telegram.error import BadRequest
    from telegram.ext import ApplicationHandlerStop, CallbackQueryHandler, CommandHandler, MessageHandler, filters

    async def ask_text(context, chat_id):
        context.user_data["yozuv"] = "wait"
        await context.bot.send_message(
            chat_id, f"Qanday yozuv kerak? ✍️ Lotin harflarida yozib yuboring ({MAX_LEN} belgigacha).\n"
                     "Masalan: Husan yoki Yangi yil muborak!")

    async def got_text(context, chat_id, text):
        text = clean(text)
        bad = bad_chars(text)
        if not text or len(text) > MAX_LEN or bad:
            context.user_data["yozuv"] = "wait"
            why = ("Bu belgilarni yoza olmayman: " + " ".join(bad[:8]) + "\nLotin harflarida, emojisiz yozing.") if bad \
                else f"Yozuv {MAX_LEN} belgidan oshmasin. Qisqaroq yozing."
            await context.bot.send_message(chat_id, why)
            return
        context.user_data["yozuv"] = "color"
        context.user_data["yozuv_text"] = text
        keys = list(COLORS)
        rows = [[B(COLORS[k][0], callback_data="y:c:" + k) for k in keys[i:i + 2]] for i in range(0, len(keys), 2)]
        await context.bot.send_message(chat_id, f"«{text}» uchun rang tanlang 🎨", reply_markup=InlineKeyboardMarkup(rows))

    async def cmd_yozuv(update, context):
        text = " ".join(context.args or [])
        if text:
            await got_text(context, update.effective_chat.id, text)
        else:
            await ask_text(context, update.effective_chat.id)

    async def on_text(update, context):
        if context.user_data.get("yozuv") == "wait" and update.message:
            await got_text(context, update.effective_chat.id, update.message.text or "")
            raise ApplicationHandlerStop

    async def leave(update, context):
        context.user_data.pop("yozuv", None)   # odam boshqa bo'limga o'tdi

    async def on_again(update, context):
        await update.callback_query.answer()
        await ask_text(context, update.callback_query.message.chat_id)

    async def on_color(update, context):
        q = update.callback_query
        await q.answer()
        chat_id, uid, bot = q.message.chat_id, q.from_user.id, context.bot
        text, key = context.user_data.get("yozuv_text"), q.data.split(":")[2]
        if not text or key not in COLORS:
            await ask_text(context, chat_id)
            return
        context.user_data.pop("yozuv", None)
        await bot.send_message(chat_id, "Yasayapman... ⏳ 1–2 daqiqa kuting.")
        try:
            data = await asyncio.to_thread(make_webm, text, key)
            item = InputSticker(sticker=data, emoji_list=[COLORS[key][4]], format=StickerFormat.VIDEO)
            for n in range(1, 20):
                pack = f"yozuv{n}_{uid}_by_{bot.username}"
                try:
                    await _put(bot, uid, pack, f"Yozuvlarim {n}", item)
                    break
                except BadRequest as e:
                    if "too_much" not in str(e).lower() and "occupied" not in str(e).lower():
                        raise
            st = (await bot.get_sticker_set(pack, **KW)).stickers[-1]
            await bot.send_sticker(chat_id, st.file_id, **KW)
            await bot.send_message(chat_id, "Tayyor! ✅", reply_markup=InlineKeyboardMarkup([
                [B("➕ To'plamimni ochish", url=f"https://t.me/addstickers/{pack}")],
                [B("✍️ Yana yozuv yasash", callback_data="y:new")]]))
        except Exception:
            log.exception("Yozuv stikerida xato")
            await bot.send_message(chat_id, "Xatolik bo'ldi 😕 Birozdan keyin /yozuv ni qayta bosing.")

    async def cmd_rtz(update, context):
        chat_id, uid, bot = update.effective_chat.id, update.effective_user.id, context.bot
        pack = f"rtz_{uid}_by_{bot.username}"
        items = [("rtz_harflar", "⭐"), ("rtz_oy", "🌙"), ("rtz_yaltirash", "✨"), ("rtz_aylanish", "🏅"), ("rtz_nur", "☀️")]
        try:
            try:
                have = len((await bot.get_sticker_set(pack, **KW)).stickers)
            except BadRequest:
                have = 0
            if have < len(items):
                await bot.send_message(chat_id, "RTZ emojilari joylanyapti... ⏳")
            with zipfile.ZipFile(os.path.join(HERE, "rtz.zip")) as z:
                for name, emo in items[have:]:
                    it = InputSticker(sticker=z.read(name + ".webm"), emoji_list=[emo], format=StickerFormat.VIDEO)
                    await _put(bot, uid, pack, "RTZ", it, sticker_type=StickerType.CUSTOM_EMOJI)
            await bot.send_message(chat_id, "RTZ emojilari tayyor! ✅ Ishlatish uchun Telegram Premium kerak.",
                                   reply_markup=InlineKeyboardMarkup([[B("➕ Emojilarni ochish", url=f"https://t.me/addemoji/{pack}")]]))
        except Exception:
            log.exception("RTZ emojida xato")
            await bot.send_message(chat_id, "Xatolik bo'ldi 😕 /rtz ni qayta bosing, qolgan joyidan davom etadi.")

    app.add_handler(CommandHandler("yozuv", cmd_yozuv))
    app.add_handler(CommandHandler("rtz", cmd_rtz))
    app.add_handler(CallbackQueryHandler(on_color, pattern=r"^y:c:"))
    app.add_handler(CallbackQueryHandler(on_again, pattern=r"^y:new$"))
    app.add_handler(CallbackQueryHandler(leave, pattern=r"^(x:|b:|gen$|new$)"), group=-1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text), group=-1)
