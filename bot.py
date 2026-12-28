import asyncio
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputSticker,
    Update,
)
from telegram.constants import StickerFormat
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import avatar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("emoji-bot")

TOKEN = os.environ["BOT_TOKEN"]
PREVIEW_BG = (235, 240, 250)
MAX_NAME = 16

# (kalit, savol, [(tugma, qiymat), ...], qatorda nechta tugma)
STEPS = [
    ("skin", "1/6. Teri rangini tanlang", [("👶🏻", "0"), ("👶🏼", "1"), ("👶🏽", "2"), ("👶🏾", "3"), ("👶🏿", "4")], 5),
    ("hair", "2/6. Soch turini tanlang",
     [("Qisqa", "short"), ("Jingalak", "curly"), ("Uzun", "long"), ("Turmak", "bun"), ("Tikka", "spiky"), ("Kal", "bald")], 3),
    ("hcolor", "3/6. Soch rangini tanlang",
     [("⚫ Qora", "black"), ("🟤 Jigarrang", "brown"), ("🟡 Sariq", "blonde"),
      ("🔴 Qizil", "red"), ("⚪ Oq-kulrang", "gray"), ("🔵 Ko'k", "blue")], 3),
    ("eyes", "4/6. Ko'z rangini tanlang",
     [("⚫ Qora", "dark"), ("🟤 Jigarrang", "brown"), ("🔵 Ko'k", "blue"), ("🟢 Yashil", "green")], 2),
    ("acc", "5/6. Qo'shimcha narsa tanlang",
     [("Yo'q", "none"), ("👓 Ko'zoynak", "glasses"), ("🕶 Qora ko'zoynak", "sun"),
      ("🧢 Kepka", "cap"), ("🧔 Soqol", "beard"), ("🥸 Mo'ylov", "mustache")], 2),
    ("shirt", "6/6. Kiyim rangini tanlang",
     [("🔴", "red"), ("🔵", "blue"), ("🟢", "green"), ("🟡", "yellow"), ("⚫", "black"), ("🟣", "purple")], 3),
]
NAME_IDX = len(STEPS)  # ism so'raladigan qadam


def preview_png(cfg):
    return avatar.to_png(avatar.render(cfg, "happy", bg=PREVIEW_BG))


def step_markup(idx):
    key, _, options, per_row = STEPS[idx]
    rows, row = [], []
    for label, value in options:
        row.append(InlineKeyboardButton(label, callback_data=f"o:{idx}:{value}"))
        if len(row) == per_row:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    if idx > 0:
        rows.append([InlineKeyboardButton("⬅️ Orqaga", callback_data=f"b:{idx}")])
    return InlineKeyboardMarkup(rows)


def name_markup():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Orqaga", callback_data=f"b:{NAME_IDX}")]])


def final_markup():
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("✅ Stikerlarni yasash", callback_data="gen")],
            [InlineKeyboardButton("✏️ Ismni o'zgartirish", callback_data="rename")],
            [InlineKeyboardButton("🔄 Qaytadan", callback_data="restart")],
        ]
    )


def caption_for(idx):
    if idx < len(STEPS):
        return STEPS[idx][1]
    return "Ismingizni yozib yuboring ✍️\nMasalan: Malohat\n\nStikerlar tagida shu ism bilan izoh yoziladi."


async def start_flow(chat_id, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["cfg"] = dict(avatar.DEFAULT_CFG)
    context.user_data["await_name"] = False
    await context.bot.send_photo(
        chat_id,
        photo=preview_png(context.user_data["cfg"]),
        caption=caption_for(0),
        reply_markup=step_markup(0),
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Salom! Men sizning qiyofangizda emoji-stikerlar yasab beraman.\n"
        "Avval qiyofangizni tanlaysiz, so'ng ismingizni yozasiz. "
        "Men esa har xil kayfiyatdagi stikerlar tayyorlayman, tagida izoh bilan, "
        "masalan: «Malohat hafa bo'ldi»."
    )
    await start_flow(update.effective_chat.id, context)


async def show_step(q, context, idx):
    cfg = context.user_data["cfg"]
    if idx < len(STEPS):
        markup = step_markup(idx)
        context.user_data["await_name"] = False
    else:
        markup = name_markup()
        context.user_data["await_name"] = True
    await q.edit_message_media(
        media=InputMediaPhoto(media=preview_png(cfg), caption=caption_for(idx)),
        reply_markup=markup,
    )


async def on_option(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if "cfg" not in context.user_data:
        await q.answer("Qaytadan boshlaymiz.")
        await start_flow(q.message.chat_id, context)
        return
    await q.answer()
    _, idx, value = q.data.split(":", 2)
    idx = int(idx)
    context.user_data["cfg"][STEPS[idx][0]] = value
    await show_step(q, context, idx + 1)


async def on_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if "cfg" not in context.user_data:
        await q.answer()
        await start_flow(q.message.chat_id, context)
        return
    await q.answer()
    idx = max(0, int(q.data.split(":")[1]) - 1)
    await show_step(q, context, idx)


async def on_restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data["cfg"] = dict(avatar.DEFAULT_CFG)
    context.user_data.pop("name", None)
    await show_step(q, context, 0)


async def on_rename(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data["await_name"] = True
    await q.message.reply_text("Yangi ismni yozib yuboring ✍️")


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("await_name") and "cfg" in context.user_data:
        name = " ".join((update.message.text or "").split())[:MAX_NAME]
        if not name:
            await update.message.reply_text("Ismni matn bilan yozing.")
            return
        context.user_data["name"] = name
        context.user_data["await_name"] = False
        cfg = context.user_data["cfg"]
        sample = avatar.EMOTIONS[3]  # "hafa bo'ldi" namunasi
        png = avatar.to_png(
            avatar.render(cfg, sample[0], bg=PREVIEW_BG, caption=sample[2].format(n=name))
        )
        await update.message.reply_photo(
            photo=png,
            caption=f"Namuna. Hammasi tayyor, {name}! Stikerlarni yasaymizmi?",
            reply_markup=final_markup(),
        )
        return
    await start_flow(update.effective_chat.id, context)


async def on_generate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    cfg = context.user_data.get("cfg")
    name = context.user_data.get("name")
    if not cfg or not name:
        await q.answer("Avval qiyofa va ismni kiriting.", show_alert=True)
        return
    await q.answer("Stikerlar yasalmoqda...")
    await context.bot.send_message(q.message.chat_id, "Stikerlar yasalmoqda, biroz kuting... ⏳")

    stickers = []
    for emo, emoji, template in avatar.EMOTIONS:
        webp = avatar.to_webp(avatar.render(cfg, emo, caption=template.format(n=name)))
        stickers.append((webp, emoji))
        await context.bot.send_sticker(q.message.chat_id, sticker=webp)
        await asyncio.sleep(0.4)
    context.user_data["stickers"] = stickers

    kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("➕ Stiker paketimga qo'shish", callback_data="pack")],
            [InlineKeyboardButton("🔄 Yangi qiyofa yasash", callback_data="new")],
        ]
    )
    await context.bot.send_message(
        q.message.chat_id,
        "Tayyor! Stikerni bosib saqlashingiz yoki hammasini o'z paketingizga qo'shishingiz mumkin.",
        reply_markup=kb,
    )


async def on_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await start_flow(q.message.chat_id, context)


async def on_pack(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    stickers = context.user_data.get("stickers")
    if not stickers:
        await q.answer("Avval stikerlarni yasang.", show_alert=True)
        return
    await q.answer("Qo'shilmoqda...")

    user_id = q.from_user.id
    bot_username = (await context.bot.get_me()).username
    name = f"u{user_id}_by_{bot_username}"
    items = [
        InputSticker(sticker=webp, emoji_list=[emoji], format=StickerFormat.STATIC)
        for webp, emoji in stickers
    ]

    try:
        try:
            await context.bot.get_sticker_set(name)
            exists = True
        except BadRequest:
            exists = False

        if exists:
            for item in items:
                await context.bot.add_sticker_to_set(user_id=user_id, name=name, sticker=item)
        else:
            await context.bot.create_new_sticker_set(
                user_id=user_id, name=name, title="Mening emojilarim", stickers=items
            )
    except Exception:
        log.exception("Paketga qo'shishda xato")
        await q.message.reply_text("Paketga qo'shib bo'lmadi. Keyinroq urinib ko'ring.")
        return

    context.user_data.pop("stickers", None)
    await q.message.reply_text(f"Qo'shildi! Paketingiz: https://t.me/addstickers/{name}")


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
    app.add_handler(CallbackQueryHandler(on_option, pattern=r"^o:"))
    app.add_handler(CallbackQueryHandler(on_back, pattern=r"^b:"))
    app.add_handler(CallbackQueryHandler(on_restart, pattern=r"^restart$"))
    app.add_handler(CallbackQueryHandler(on_rename, pattern=r"^rename$"))
    app.add_handler(CallbackQueryHandler(on_generate, pattern=r"^gen$"))
    app.add_handler(CallbackQueryHandler(on_new, pattern=r"^new$"))
    app.add_handler(CallbackQueryHandler(on_pack, pattern=r"^pack$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    log.info("Bot ishga tushdi")
    # Yangi Python versiyalarida event loop o'zi yaratilmaydi
    asyncio.set_event_loop(asyncio.new_event_loop())
    app.run_polling()


if __name__ == "__main__":
    main()
