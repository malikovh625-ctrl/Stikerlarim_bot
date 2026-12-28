# Emoji-stiker bot

Foydalanuvchi o'z qiyofasini tugmalar bilan tanlaydi (teri, soch turi va rangi, ko'z rangi,
ko'zoynak/kepka/soqol/mo'ylov, kiyim rangi), so'ng ismini yozadi. Bot shu qiyofada 11 xil
kayfiyatdagi stiker yasaydi va tagiga izoh yozadi, masalan: «Malohat hafa bo'ldi».
Stikerlarni o'z paketiga qo'shish mumkin.

Rasmlar tashqi xizmatsiz, Pillow bilan bevosita chiziladi.

## Fayllar
- `bot.py` — Telegram bot
- `avatar.py` — qiyofani va izohni chizish
- `font.ttf` — izoh uchun shrift (DejaVu Sans Bold)
- `requirements.txt`

## Ishga tushirish (Render)
1. @BotFather'da yangi bot yarating, tokenni oling.
2. Barcha fayllarni GitHub'ga yuklang.
3. Render'da **Web Service**: Build `pip install -r requirements.txt`, Start `python bot.py`.
4. Environment'ga `BOT_TOKEN` qo'shing.
