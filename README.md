# Emoji-stiker bot

Foydalanuvchi o'z qiyofasini tugmalar bilan tanlaydi (teri, soch turi va rangi, ko'z rangi,
ko'zoynak/kepka/soqol/mo'ylov, kiyim rangi). Bot esa shu qiyofada 6 xil kayfiyatdagi
stiker yasab beradi: 😀 😂 😍 😢 😡 😮 — va xohlasa o'z stiker paketiga qo'shadi.

Rasmlar tashqi xizmatsiz, Pillow bilan bevosita chiziladi.

## Fayllar
- `bot.py` — Telegram bot
- `avatar.py` — qiyofani chizish
- `requirements.txt`

## Ishga tushirish (Render)
1. @BotFather'da yangi bot yarating, tokenni oling.
2. Barcha fayllarni GitHub'ga yuklang.
3. Render'da **Web Service**: Build `pip install -r requirements.txt`, Start `python bot.py`.
4. Environment'ga `BOT_TOKEN` qo'shing.
