"""Telegram-бот: присылаешь лекцию, получаешь главное, слайды в PDF и карточки."""

import asyncio
import io
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import BufferedInputFile, Message
from dotenv import load_dotenv
from pypdf import PdfReader

from slides import build_pdf
from summarizer import format_text, summarize

load_dotenv()  # токен берём из файла .env, а не из кода
TOKEN = os.getenv("BOT_TOKEN")
MIN_CHARS = 300          # короче этого сжимать нечего
MAX_FILE_MB = 15

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()

HELP = (
    "Пришли мне лекцию:\n"
    "• текстом в сообщении\n"
    "• файлом .txt или .pdf\n\n"
    "В ответ получишь главные мысли, слайды в PDF и карточки для повторения."
)


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer("Привет! Я сжимаю лекции до главного 📚\n\n" + HELP)


@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(HELP)


@dp.message(F.document)
async def on_document(message: Message, bot: Bot):
    doc = message.document
    name = (doc.file_name or "").lower()
    if doc.file_size and doc.file_size > MAX_FILE_MB * 1024 * 1024:
        await message.answer(f"Файл слишком большой. Максимум {MAX_FILE_MB} МБ.")
        return
    if not name.endswith((".txt", ".pdf")):
        await message.answer("Пока умею читать только .txt и .pdf.")
        return

    buf = io.BytesIO()
    await bot.download(doc, destination=buf)
    data = buf.getvalue()

    try:
        text = extract_pdf(data) if name.endswith(".pdf") else data.decode("utf-8", "ignore")
    except Exception:
        logging.exception("Не удалось прочитать файл")
        await message.answer("Не получилось прочитать файл. Он не повреждён?")
        return

    title = os.path.splitext(doc.file_name)[0]
    await process(message, text, title)


@dp.message(F.text)
async def on_text(message: Message):
    await process(message, message.text, "Конспект лекции")


async def process(message: Message, text: str, title: str):
    if len(text.strip()) < MIN_CHARS:
        await message.answer("Текст слишком короткий. Пришли лекцию хотя бы на абзац-два.")
        return

    await message.answer("⏳ Читаю лекцию...")
    # Тяжёлую работу выносим в отдельный поток, чтобы бот не «зависал» для других
    summary = await asyncio.to_thread(summarize, text)
    if not summary.key_sentences:
        await message.answer("Не нашёл в тексте связных предложений. Это точно лекция?")
        return
    pdf = await asyncio.to_thread(build_pdf, summary, title)

    for part in split_message(format_text(summary)):
        await message.answer(part)
    await message.answer_document(BufferedInputFile(pdf, filename=f"{title}_слайды.pdf"),
                                  caption="🖼 Слайды и карточки для повторения")


def extract_pdf(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def split_message(text: str, limit: int = 4000) -> list[str]:
    """Telegram не пропускает сообщения длиннее 4096 символов."""
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        cut = cut if cut > 0 else limit
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    parts.append(text)
    return parts


async def main():
    if not TOKEN:
        raise SystemExit("Нет BOT_TOKEN. Создай файл .env по образцу .env.example")
    bot = Bot(TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
