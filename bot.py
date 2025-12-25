from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

import time
from io import BytesIO
from PIL import Image
import pytesseract
from dotenv import load_dotenv
from groq import Groq
import os

# ===================== ENV =====================
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

if not GROQ_API_KEY:
    raise Exception("❌ Нет GROQ_API_KEY в .env")
if not TELEGRAM_BOT_TOKEN:
    raise Exception("❌ Нет TELEGRAM_BOT_TOKEN в .env")

# ===================== GROQ =====================
client = Groq(api_key=GROQ_API_KEY)

# ===================== OCR =====================
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ===================== АНТИФЛУД =====================
FLOOD_TIMEOUT = 3
last_message_time = {}

# ===================== SYSTEM PROMPT =====================
SYSTEM_PROMPT = (
    "Ты — ИИ помощник для задач и справочных вопросов...\n"
)

# ===================== UI =====================
def main_menu():
    keyboard = [
        [InlineKeyboardButton("📝 Задать вопрос", callback_data="ask")],
        [InlineKeyboardButton("📷 Решить задачу по фото", callback_data="photo")],
        [InlineKeyboardButton("ℹ️ Помощь", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "ask":
        await query.message.reply_text("📝 Напиши вопрос текстом")
    elif query.data == "photo":
        await query.message.reply_text("📷 Отправь фото с задачей")
    elif query.data == "help":
        await query.message.reply_text(
            "ℹ️ Я умею:\n"
            "• решать задачи\n"
            "• распознавать фото\n"
            "• давать ответы строго по условию"
        )

# ===================== START =====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Привет!\nЯ решаю задачи.\nВыбери действие:",
        reply_markup=main_menu()
    )

# ===================== HELP =====================
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Возможности бота:\n"
        "📝 Ответы на вопросы\n"
        "📷 Распознавание фото\n"
    )

# ===================== АНТИФЛУД =====================
def is_flood(user_id: int) -> bool:
    now = time.time()
    last = last_message_time.get(user_id, 0)
    if now - last < FLOOD_TIMEOUT:
        return True
    last_message_time[user_id] = now
    return False

# ===================== TEXT =====================
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if is_flood(user_id):
        return

    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": update.message.text},
            ]
        )

        answer = completion.choices[0].message.content
        await update.message.reply_text(answer)

    except Exception as e:
        print("GROQ ERROR:", e)
        await update.message.reply_text("❌ Ошибка обработки запроса")

# ===================== PHOTO =====================
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if is_flood(user_id):
        return

    try:
        await update.message.reply_text("📷 Распознаю текст...")

        photo = update.message.photo[-1]
        file = await photo.get_file()
        bio = BytesIO()
        await file.download_to_memory(out=bio)
        bio.seek(0)

        image = Image.open(bio)
        text = pytesseract.image_to_string(image, lang="rus+eng").strip()

        if not text:
            await update.message.reply_text("❌ Не удалось распознать текст")
            return

        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ]
        )

        answer = completion.choices[0].message.content
        await update.message.reply_text(answer)

    except Exception as e:
        print("PHOTO ERROR:", e)
        await update.message.reply_text("❌ Ошибка обработки фото")

# ===================== MAIN =====================
def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(menu_callback))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    print("🤖 Бот запущен")
    app.run_polling()

if __name__ == "__main__":
    main()
