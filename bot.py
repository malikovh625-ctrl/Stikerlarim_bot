import asyncio
import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputSticker,
    Update,
)
from telegram.constants import StickerFormat
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import ai
import avatar
import yozuv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("emoji-bot")

TOKEN = os.environ["BOT_TOKEN"]
MAX_NAME = 16

# tanlash qadamlari: kalit -> (katalog rasmi, nechta variant, savol)
CHOICES = {
    "skin": ("skin", 5, "Teri rangini tanlang"),
    "hair": ("hair", 40, "Soch turmagini tanlang"),
    "hcolor": ("hcolor", 15, "Soch rangini tanlang"),
    "eyes": ("eyes", 20, "Ko'z rangini tanlang"),
    "glasses": ("glasses", 20, "Ko'zoynakni tanlang"),
    "hat": ("hat", 30, "Bosh kiyimni tanlang"),
    "beard": ("beard", 35, "Soqolni tanlang"),
    "outfit": ("outfit", 40, "Formani tanlang"),
    "shoes": ("shoes", 20, "Oyoq kiyimni tanlang"),
}
ORDER = ["skin", "hair", "hcolor", "eyes", "extras", "outfit", "shoes"]
TOTAL = 7  # ko'rsatiladigan qadamlar soni
EXTRA_KEYS = ("glasses", "hat", "beard")

FILE_IDS = {}  # katalog rasmlarini qayta yuklamaslik uchun


def kb_back(step):
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Orqaga", callback_data=f"b:{step}")]])


def step_number(step):
    if step in ORDER:
        return ORDER.index(step) + 1
    if step in EXTRA_KEYS:
        return ORDER.index("extras") + 1
    return TOTAL


def prev_step(step):
    if step in ORDER:
        i = ORDER.index(step)
        return ORDER[i - 1] if i > 0 else "name"
    if step in EXTRA_KEYS:
        return "extras"
    if step == "look":
        return "shoes"
    return "name"


async def send_catalog(context, chat_id, key, caption, markup):
    """Katalog rasmini yuboradi (birinchi marta fayl, keyin file_id bilan)."""
    fid = FILE_IDS.get(key)
    photo = fid if fid else avatar.catalog_bytes(key)
    msg = await context.bot.send_photo(chat_id, photo=photo, caption=caption, reply_markup=markup)
    if not fid and msg.photo:
        FILE_IDS[key] = msg.photo[-1].file_id
    return msg


async def go(context: ContextTypes.DEFAULT_TYPE, chat_id, step):
    """Berilgan qadamni ko'rsatadi."""
    ud = context.user_data
    ud["step"] = step
    if step == "name":
        await context.bot.send_message(
            chat_id,
            "Ismingizni yozib yuboring ✍️\nMasalan: Malohat\n\nStikerlar tagidagi izohlarda shu ism bo'ladi.",
        )
        return
    if step == "extras":
        kb = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("1️⃣ Yo'q, kerakmas", callback_data="x:none")],
                [InlineKeyboardButton("2️⃣ Ko'zoynak 👓", callback_data="x:glasses")],
                [InlineKeyboardButton("3️⃣ Bosh kiyim 🧢", callback_data="x:hat")],
                [InlineKeyboardButton("4️⃣ Soqol 🧔", callback_data="x:beard")],
                [InlineKeyboardButton("⬅️ Orqaga", callback_data="b:extras")],
            ]
        )
        await context.bot.send_message(
            chat_id, f"{step_number('extras')}/{TOTAL}. Qo'shimcha vositalar bo'ladimi?", reply_markup=kb
        )
        return
    if step == "look":
        cfg = ud["cfg"]
        png = await asyncio.to_thread(lambda: avatar.to_jpeg(avatar.render_look(cfg)))
        kb = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("✅ Tayyorlash", callback_data="gen")],
                [InlineKeyboardButton("⬅️ Orqaga", callback_data="b:look")],
            ]
        )
        await context.bot.send_photo(
            chat_id,
            photo=png,
            caption=f"Mana sizning qiyofangiz, {ud.get('name', '')}! 40 ta stiker yasaymizmi?",
            reply_markup=kb,
        )
        return
    key, count, question = CHOICES[step]
    caption = f"{step_number(step)}/{TOTAL}. {question}\nRasmdagi raqamni yozib yuboring (1–{count}) 👇"
    await send_catalog(context, chat_id, key, caption, kb_back(step))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["cfg"] = dict(avatar.DEFAULT_CFG)
    await update.message.reply_text(
        "Salom! 👋 Men sizning qiyofangizda 40 ta stiker yasab beraman.\n"
        "Avval qiyofangizni tanlaysiz, so'ng stikerlarni tayyorlayman.\n\n"
        "✨ Animatsiyali yozuv kerakmi? /yozuv ni bosing."
    )
    await go(context, update.effective_chat.id, "name")


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ud = context.user_data
    step = ud.get("step")
    text = (update.message.text or "").strip()
    if not step or "cfg" not in ud:
        await start(update, context)
        return
    chat_id = update.effective_chat.id

    if step == "name":
        name = " ".join(text.split())[:MAX_NAME]
        if not name:
            await update.message.reply_text("Ismni matn bilan yozing.")
            return
        ud["name"] = name
        await go(context, chat_id, "skin")
        return

    if step in CHOICES:
        count = CHOICES[step][1]
        if not text.isdigit() or not (1 <= int(text) <= count):
            await update.message.reply_text(f"1 dan {count} gacha bo'lgan raqamni yozing.")
            return
        ud["cfg"][step] = int(text)
        if step in EXTRA_KEYS:
            await go(context, chat_id, "outfit")
        elif step == "shoes":
            await go(context, chat_id, "look")
        else:
            nxt = ORDER[ORDER.index(step) + 1]
            await go(context, chat_id, nxt)
        return

    await update.message.reply_text("Pastdagi tugmalardan birini tanlang 👆")


async def on_extra(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    ud = context.user_data
    if "cfg" not in ud:
        await q.answer("Qaytadan boshlaymiz. /start bosing.", show_alert=True)
        return
    await q.answer()
    choice = q.data.split(":")[1]
    for k in EXTRA_KEYS:
        ud["cfg"][k] = 0
    if choice == "none":
        await go(context, q.message.chat_id, "outfit")
    else:
        await go(context, q.message.chat_id, choice)


async def on_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if "cfg" not in context.user_data:
        await q.answer("Qaytadan boshlaymiz. /start bosing.", show_alert=True)
        return
    await q.answer()
    cur = q.data.split(":")[1]
    await go(context, q.message.chat_id, prev_step(cur))


def _build_all(cfg, name):
    items = [None] * 40
    ai_sheets = 0
    if ai.enabled() and ai.budget_ok():
        for k in range(4):
            try:
                cuts = ai.cut_stickers(ai.generate_sheet(cfg, k))
                for j in range(10):
                    i = k * 10 + j
                    items[i] = ai.compose(cuts[j], avatar.STICKERS[i][2], name)
                ai_sheets += 1
            except Exception:
                log.exception("AI varaq %s yasalmadi, oddiy variant ishlatiladi", k + 1)
    for i in range(40):
        if items[i] is None:
            items[i] = avatar.make_sticker(cfg, name, i)[0]
    emojis = [avatar.STICKERS[i][4] for i in range(40)]
    webps = [avatar.to_webp(im) for im in items]
    sheet = avatar.to_jpeg(avatar.sticker_sheet(items, cols=8, cell=170), 85)
    return webps, emojis, sheet, ai_sheets


async def on_generate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    ud = context.user_data
    cfg, name = ud.get("cfg"), ud.get("name")
    if not cfg or not name:
        await q.answer("Avval qiyofa va ismni kiriting. /start bosing.", show_alert=True)
        return
    if ud.get("busy"):
        await q.answer("Stikerlar tayyorlanmoqda, kuting...", show_alert=True)
        return
    ud["busy"] = True
    await q.answer("Tayyorlanmoqda...")
    chat_id = q.message.chat_id
    await context.bot.send_message(chat_id, "40 ta stiker tayyorlanmoqda, 1–4 daqiqa kuting... ⏳")
    try:
        webps, emojis, sheet, ai_sheets = await asyncio.to_thread(_build_all, dict(cfg), name)
        log.info("AI varaqlar: %s/4", ai_sheets)
        await context.bot.send_photo(chat_id, photo=sheet, caption="Stikerlaringiz namunasi 👇")

        user_id = q.from_user.id
        bot_username = (await context.bot.get_me()).username
        pack = f"s{user_id}x{int(time.time())}_by_{bot_username}"
        title = f"{name} stikerlari"[:64]
        items = [
            InputSticker(sticker=w, emoji_list=[e], format=StickerFormat.STATIC)
            for w, e in zip(webps, emojis)
        ]
        kw = dict(read_timeout=180, write_timeout=180, connect_timeout=30, pool_timeout=30)
        try:
            await context.bot.create_new_sticker_set(user_id=user_id, name=pack, title=title, stickers=items, **kw)
        except Exception:
            log.exception("Hammasini birdan yuklab bo'lmadi, birma-bir urinamiz")
            await context.bot.create_new_sticker_set(user_id=user_id, name=pack, title=title, stickers=items[:1], **kw)
            for it in items[1:]:
                await context.bot.add_sticker_to_set(user_id=user_id, name=pack, sticker=it, **kw)
        kb = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("➕ Stikerlarni qo'shish", url=f"https://t.me/addstickers/{pack}")],
                [InlineKeyboardButton("🔄 Yangi qiyofa yasash", callback_data="new")],
            ]
        )
        await context.bot.send_message(chat_id, "Tayyor! ✅ Pastdagi tugmani bosing:", reply_markup=kb)
    except Exception:
        log.exception("Stiker yasashda xato")
        await context.bot.send_message(chat_id, "Xatolik bo'ldi 😕 Birozdan keyin qayta urinib ko'ring.")
    finally:
        ud["busy"] = False


async def on_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data.clear()
    context.user_data["cfg"] = dict(avatar.DEFAULT_CFG)
    await go(context, q.message.chat_id, "name")


class Ping(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


def run_http():
    port = int(os.environ.get("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), Ping).serve_forever()


def main():
    threading.Thread(target=run_http, daemon=True).start()

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler(["start", "help", "new"], start))
    app.add_handler(CallbackQueryHandler(on_extra, pattern=r"^x:"))
    app.add_handler(CallbackQueryHandler(on_back, pattern=r"^b:"))
    app.add_handler(CallbackQueryHandler(on_generate, pattern=r"^gen$"))
    app.add_handler(CallbackQueryHandler(on_new, pattern=r"^new$"))
    yozuv.register(app)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    log.info("Bot ishga tushdi")
    # Yangi Python versiyalarida event loop o'zi yaratilmaydi
    asyncio.set_event_loop(asyncio.new_event_loop())
    app.run_polling()


if __name__ == "__main__":
    main()
