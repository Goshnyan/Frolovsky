import asyncio
import logging
import os
from html import escape as html_escape
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonWebApp,
    Message,
    WebAppInfo,
)
from dotenv import load_dotenv

DEFAULT_WEBAPP_URL = "https://goshnyan.github.io/Frolovsky/"
BASE_DIR = Path(__file__).resolve().parent
BANNER_PATH = BASE_DIR.parent / "tg-banner.png"

load_dotenv(BASE_DIR / ".env")
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", DEFAULT_WEBAPP_URL).strip() or DEFAULT_WEBAPP_URL

dp = Dispatcher()


def build_welcome_caption(first_name: str | None) -> str:
    """Build personalized HTML welcome message matching Cloudflare Worker."""
    clean = (first_name or "").strip()
    hello = f"Привет, {html_escape(clean)}!" if clean else "Привет!"
    return (
        f"{hello} Добро пожаловать в <b>Frolovsky — справочник 102 группы</b> (СКФ РГУП · 1 курс ЗФО).\n\n"
        "Внутри собрано всё нужное к декабрьской сессии, зачётам и экзаменам: расчёт твоих вариантов по 14 дисциплинам, "
        "расписание всех 90 пар, генератор титульника .docx по ГОСТ, контакты преподавателей и тренажёр по экзаменационным вопросам.\n\n"
        "Открой мини-приложение прямо здесь в Telegram или перейди на сайт в браузере:"
    )


def webapp_keyboard(is_private: bool = True) -> InlineKeyboardMarkup | None:
    if not WEBAPP_URL.startswith("https://"):
        return None
    app_btn = (
        InlineKeyboardButton(text="Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL))
        if is_private
        else InlineKeyboardButton(text="Открыть приложение", url=WEBAPP_URL)
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [app_btn],
            [InlineKeyboardButton(text="Открыть сайт в браузере", url=WEBAPP_URL)],
        ]
    )


async def send_welcome(message: Message) -> None:
    is_private = message.chat.type == "private"
    kb = webapp_keyboard(is_private=is_private)
    first_name = message.from_user.first_name if message.from_user else None
    caption = build_welcome_caption(first_name)
    if BANNER_PATH.exists():
        try:
            await message.answer_photo(
                photo=FSInputFile(BANNER_PATH),
                caption=caption,
                parse_mode="HTML",
                reply_markup=kb,
            )
            return
        except Exception as exc:
            logging.warning("Failed to send welcome photo, falling back to text: %s", exc)
    await message.answer(
        caption,
        parse_mode="HTML",
        reply_markup=kb,
        disable_web_page_preview=True,
    )


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await send_welcome(message)


@dp.message(F.chat.type == "private")
async def on_private_message(message: Message) -> None:
    await send_welcome(message)


async def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN.startswith("вставьте"):
        raise SystemExit("Задайте BOT_TOKEN в файле bot/.env (см. bot/.env.example)")
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=BOT_TOKEN)
    if WEBAPP_URL.startswith("https://"):
        try:
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text="Открыть",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            )
        except Exception as exc:
            logging.warning("Failed to set chat menu button: %s", exc)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
