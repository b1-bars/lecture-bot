"""Собирает PDF со слайдами из результата summarizer.summarize()."""

import io
import os

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from summarizer import Summary

W, H = landscape(A4)
MARGIN = 60
BG = HexColor("#0F172A")       # тёмно-синий фон
ACCENT = HexColor("#38BDF8")   # голубой акцент
TEXT = HexColor("#F1F5F9")
MUTED = HexColor("#94A3B8")

# Шрифт с кириллицей: на Windows берём Arial, на Linux — DejaVu.
FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
]


def _register_fonts() -> tuple[str, str]:
    for regular, bold in FONT_CANDIDATES:
        if os.path.exists(regular) and os.path.exists(bold):
            pdfmetrics.registerFont(TTFont("Body", regular))
            pdfmetrics.registerFont(TTFont("Bold", bold))
            return "Body", "Bold"
    raise RuntimeError("Не найден шрифт с кириллицей. Добавь путь в FONT_CANDIDATES.")


FONT, FONT_BOLD = _register_fonts()


def _background(c, page: int, total: int):
    c.setFillColor(BG)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(ACCENT)
    c.rect(0, H - 8, W, 8, stroke=0, fill=1)
    c.setFillColor(MUTED)
    c.setFont(FONT, 11)
    c.drawRightString(W - MARGIN, 30, f"{page} / {total}")


def _title(c, text: str, y: float, size: int = 34) -> float:
    c.setFillColor(TEXT)
    c.setFont(FONT_BOLD, size)
    for line in simpleSplit(text, FONT_BOLD, size, W - 2 * MARGIN):
        c.drawString(MARGIN, y, line)
        y -= size * 1.25
    return y


def _bullets(c, items: list[str], y: float, size: int = 20) -> float:
    max_w = W - 2 * MARGIN - 30
    for item in items:
        lines = simpleSplit(item, FONT, size, max_w)
        c.setFillColor(ACCENT)
        c.circle(MARGIN + 8, y + size * 0.3, 4, stroke=0, fill=1)
        c.setFillColor(TEXT)
        c.setFont(FONT, size)
        for line in lines:
            c.drawString(MARGIN + 30, y, line)
            y -= size * 1.35
        y -= size * 0.6
    return y


def _chunks(items: list[str], max_chars: int = 420) -> list[list[str]]:
    """Делит пункты по слайдам, чтобы текст влезал на страницу."""
    pages, current, size = [], [], 0
    for it in items:
        if current and (size + len(it) > max_chars or len(current) == 4):
            pages.append(current)
            current, size = [], 0
        current.append(it)
        size += len(it)
    if current:
        pages.append(current)
    return pages


def build_pdf(summary: Summary, title: str = "Конспект лекции") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(W, H))
    c.setTitle(title)

    content_pages = _chunks(summary.key_sentences)
    # Вопросы и ответы на разных слайдах: сначала вспоминаешь сам, потом проверяешь
    card_pages = _chunks([f"{n}. {q}" for n, (q, _) in enumerate(summary.flashcards, 1)])
    answers = [f"{n}. {a}" for n, (_, a) in enumerate(summary.flashcards, 1)]
    total = 1 + len(content_pages) + 1 + len(card_pages) + (1 if answers else 0)
    page = 1

    # Титульный слайд
    _background(c, page, total)
    y = _title(c, title, H / 2 + 60, size=44)
    c.setFillColor(MUTED)
    c.setFont(FONT, 18)
    c.drawString(MARGIN, y - 10, f"{len(summary.key_sentences)} ключевых мыслей "
                                 f"из {summary.total_sentences} предложений")
    c.showPage()

    # Слайды с главным: заголовок — главное ключевое слово этой группы
    for i, items in enumerate(content_pages, 1):
        page += 1
        _background(c, page, total)
        heading = "Главное" if len(content_pages) == 1 else f"Главное, часть {i}"
        y = _title(c, heading, H - 90)
        _bullets(c, items, y - 20)
        c.showPage()

    # Ключевые термины
    page += 1
    _background(c, page, total)
    y = _title(c, "Ключевые термины", H - 90)
    _bullets(c, summary.keywords, y - 20, size=24)
    c.showPage()

    # Карточки для повторения
    for items in card_pages:
        page += 1
        _background(c, page, total)
        y = _title(c, "Проверь себя: вставь пропущенное слово", H - 90, size=28)
        _bullets(c, items, y - 20, size=17)
        c.showPage()

    if answers:
        page += 1
        _background(c, page, total)
        y = _title(c, "Ответы", H - 90)
        _bullets(c, [", ".join(answers)], y - 20, size=20)
        c.showPage()

    c.save()
    return buf.getvalue()

