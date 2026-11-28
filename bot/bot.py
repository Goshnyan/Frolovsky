import asyncio
import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from dotenv import load_dotenv

try:
    from zoneinfo import ZoneInfo
    MSK = ZoneInfo("Europe/Moscow")
except Exception:
    MSK = timezone(timedelta(hours=3))

BASE_DIR = Path(__file__).resolve().parent
DATA_JS_PATH = BASE_DIR.parent / "data.js"
SUBSCRIBERS_PATH = BASE_DIR / "subscribers.json"

load_dotenv(BASE_DIR / ".env")
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
REMINDER_HOUR = int(os.getenv("REMINDER_HOUR", "20"))
REMINDER_MINUTE = int(os.getenv("REMINDER_MINUTE", "0"))


def load_schedule() -> list[dict]:
    """Load window.SCHEDULE_DATA directly from ../data.js without duplication."""
    raw = DATA_JS_PATH.read_text(encoding="utf-8")
    m = re.search(r"window\.SCHEDULE_DATA\s*=\s*(\[[\s\S]*?\]);", raw)
    if not m:
        raise RuntimeError("Не удалось найти window.SCHEDULE_DATA в ../data.js")
    items = json.loads(m.group(1))
    items.sort(key=lambda x: (x["isoDate"], x["startTime"], x["pair"]))
    return items


def load_subscribers() -> set[int]:
    """Load subscribed chat IDs from subscribers.json."""
    if not SUBSCRIBERS_PATH.exists():
        return set()
    try:
        data = json.loads(SUBSCRIBERS_PATH.read_text(encoding="utf-8"))
        return {int(x) for x in data if isinstance(x, (int, str))}
    except Exception:
        return set()


def save_subscribers(subs: set[int]) -> None:
    """Persist subscribed chat IDs atomically."""
    SUBSCRIBERS_PATH.write_text(json.dumps(sorted(subs), indent=2), encoding="utf-8")


def format_day_schedule(items: list[dict], title: str) -> str:
    """Format a chronological schedule digest for Telegram."""
    if not items:
        return f"<b>{title}</b>\nЗанятий по расписанию нет."
    head = items[0]
    lines = [f"<b>{title} ({head['date']} — {head['dow']})</b>"]
    for it in items:
        stream = "Поток (гр. 1–5)" if it.get("isStream") else "Только гр. 102"
        mark = "⚠️ " if it["type"] == "Консультация" else "• "
        lines.append(
            f"{mark}<b>{it['time']}</b> — {it['subjectName']}\n"
            f"   <i>{it['type']}</i> | Ауд. <b>{it['room']}</b> | {it['teacher']} ({stream})"
        )
    return "\n".join(lines)


def webapp_keyboard() -> InlineKeyboardMarkup | None:
    if WEBAPP_URL.startswith("https://"):
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Открыть справочник 102 группы", web_app=WebAppInfo(url=WEBAPP_URL))]
            ]
        )
    return None


dp = Dispatcher()
SCHEDULE = load_schedule()


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    kb = webapp_keyboard()
    extra = "" if kb else "\n<i>(Укажите HTTPS-адрес в WEBAPP_URL в .env для кнопки Mini App.)</i>"
    text = (
        "<b>Frolovsky — справочник 102 группы (СКФ РГУП)</b>\n\n"
        "Доступные команды:\n"
        "/today — пары на сегодня\n"
        "/tomorrow — пары на завтра\n"
        "/next — ближайшая пара или консультация\n"
        "/notify_on — включить вечерние напоминания\n"
        "/notify_off — отключить напоминания"
        + extra
    )
    await message.answer(text, parse_mode="HTML", reply_markup=kb)


@dp.message(Command("today"))
async def cmd_today(message: Message) -> None:
    today_iso = datetime.now(MSK).strftime("%Y-%m-%d")
    day_items = [x for x in SCHEDULE if x["isoDate"] == today_iso]
    await message.answer(format_day_schedule(day_items, "Пары на сегодня"), parse_mode="HTML")


@dp.message(Command("tomorrow"))
async def cmd_tomorrow(message: Message) -> None:
    tmr_iso = (datetime.now(MSK) + timedelta(days=1)).strftime("%Y-%m-%d")
    day_items = [x for x in SCHEDULE if x["isoDate"] == tmr_iso]
    await message.answer(format_day_schedule(day_items, "Пары на завтра"), parse_mode="HTML")


@dp.message(Command("next"))
async def cmd_next(message: Message) -> None:
    now = datetime.now(MSK)
    for it in SCHEDULE:
        end_dt = datetime.strptime(f"{it['isoDate']} {it['endTime']}", "%Y-%m-%d %H:%M").replace(tzinfo=MSK)
        if end_dt > now:
            start_dt = datetime.strptime(f"{it['isoDate']} {it['startTime']}", "%Y-%m-%d %H:%M").replace(tzinfo=MSK)
            status = "Сейчас идёт пара" if start_dt <= now else "Ближайшая пара"
            await message.answer(format_day_schedule([it], status), parse_mode="HTML")
            return
    await message.answer("Все занятия декабрьской сессии (01.12–29.12.2026) завершены. Даты экзаменов после 29.12 уточняйте в деканате.")


@dp.message(Command("notify_on"))
async def cmd_notify_on(message: Message) -> None:
    subs = load_subscribers()
    subs.add(message.chat.id)
    save_subscribers(subs)
    await message.answer(
        f"Вечерние уведомления включены. Буду присылать расписание на следующий учебный день в {REMINDER_HOUR:02d}:{REMINDER_MINUTE:02d} МСК."
    )


@dp.message(Command("notify_off"))
async def cmd_notify_off(message: Message) -> None:
    subs = load_subscribers()
    subs.discard(message.chat.id)
    save_subscribers(subs)
    await message.answer("Напоминания отключены.")


async def reminder_loop(bot: Bot) -> None:
    last_sent_date: str | None = None
    while True:
        now = datetime.now(MSK)
        today_key = now.strftime("%Y-%m-%d")
        if now.hour == REMINDER_HOUR and now.minute == REMINDER_MINUTE and last_sent_date != today_key:
            tmr_iso = (now + timedelta(days=1)).strftime("%Y-%m-%d")
            day_items = [x for x in SCHEDULE if x["isoDate"] == tmr_iso]
            if day_items:
                msg = format_day_schedule(day_items, "Напоминание: расписание на завтра")
                for chat_id in load_subscribers():
                    try:
                        await bot.send_message(chat_id, msg, parse_mode="HTML")
                    except Exception as exc:
                        logging.warning("Failed reminder to %s: %s", chat_id, exc)
            last_sent_date = today_key
        await asyncio.sleep(30)


async def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN.startswith("вставьте"):
        raise SystemExit("Задайте BOT_TOKEN в файле bot/.env (см. bot/.env.example)")
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=BOT_TOKEN)
    asyncio.create_task(reminder_loop(bot))
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
