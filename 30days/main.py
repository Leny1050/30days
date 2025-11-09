import asyncio, json, os
from datetime import datetime
from typing import Dict, List

import pytz
from aiogram import Bot, Dispatcher, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv

from ai_module import ai_coach_reply
from storage_sqlite import init_db, upsert_user, get_user, list_users, log_sent, was_sent

# ------------ env
load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TIMEZONE_DEFAULT = os.getenv("TIMEZONE", "Europe/Chisinau")
MODE = os.getenv("MODE", "webhook").lower()   # webhook | polling
USE_G4F = os.getenv("USE_G4F", "true").lower() == "true"
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "secret")
PUBLIC_URL = os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL")

assert BOT_TOKEN, "Нужен TELEGRAM_BOT_TOKEN"

bot = Bot(token=BOT_TOKEN, parse_mode=ParseMode.HTML)
dp = Dispatcher()
router = Router()
scheduler = AsyncIOScheduler(timezone=TIMEZONE_DEFAULT)

# ------------ данные
with open("schedule.json","r",encoding="utf-8") as f:
    RAW_SCHEDULE: Dict[str, List[Dict[str,str]]] = json.load(f)

WEEK_FOCUS = {
    1: "Старт, порядок, базовая энергия",
    2: "Фокус и регулярность, прокачка одного навыка",
    3: "Портфолио и первые шаги к деньгам",
    4: "Закрепление, публикация, монетизация"
}

def weekday_key(dt: datetime, tz: str) -> str:
    return dt.astimezone(pytz.timezone(tz)).strftime("%A").lower()

def ensure_user_record(chat_id: int):
    u = get_user(chat_id)
    if not u:
        upsert_user(chat_id, {"tz": TIMEZONE_DEFAULT, "week": 1, "use_ai": USE_G4F, "started_at": datetime.utcnow().isoformat()})

async def send_reminder(chat_id: int, text: str):
    await bot.send_message(chat_id, text)

def schedule_day_jobs_for_user(chat_id: int, tz: str):
    # удаляем старые задачи
    for job in scheduler.get_jobs():
        if job.id and job.id.startswith(f"u{chat_id}_"):
            scheduler.remove_job(job.id)
    dow_map = {"monday":"mon","tuesday":"tue","wednesday":"wed","thursday":"thu","friday":"fri","saturday":"sat","sunday":"sun"}
    for day_name, tasks in RAW_SCHEDULE.items():
        for idx, task in enumerate(tasks):
            hh, mm = map(int, task["time"].split(":"))
            job_id = f"u{chat_id}_{day_name}_{idx}"
            scheduler.add_job(
                func=push_if_not_sent,
                trigger=CronTrigger(day_of_week=dow_map[day_name], hour=hh, minute=mm, timezone=tz),
                id=job_id,
                args=[chat_id, day_name, f"{hh:02d}:{mm:02d}", task["text"], tz],
                replace_existing=True,
                misfire_grace_time=90
            )

async def push_if_not_sent(chat_id: int, day_name: str, hhmm: str, text: str, tz: str):
    now = datetime.now(pytz.timezone(tz))
    stamp = f"{now.strftime('%Y-%m-%d')}|{day_name}|{hhmm}"
    if not was_sent(chat_id, stamp):
        await send_reminder(chat_id, text)
        log_sent(chat_id, stamp)

def reschedule_all_users():
    for u in list_users():
        schedule_day_jobs_for_user(u["chat_id"], u.get("tz", TIMEZONE_DEFAULT))

# ------------ handlers
@router.message(Command("start"))
async def cmd_start(message: Message):
    ensure_user_record(message.chat.id)
    upsert_user(message.chat.id, {"first_name": message.from_user.first_name or ""})
    schedule_day_jobs_for_user(message.chat.id, get_user(message.chat.id).get("tz", TIMEZONE_DEFAULT))
    await message.answer(
        "👋 Привет! Я буду присылать напоминания по твоему графику.\n"
        "Команды:\n"
        "• /today — план на сегодня\n"
        "• /week — текущая неделя и её фокус\n"
        "• /setweek 1..4 — установить неделю\n"
        "• /settimezone Europe/Chisinau — таймзона\n"
        "• /ask <вопрос> — ИИ-коуч (g4f)\n"
        "• /toggle_ai — включить/выключить ИИ\n"
        "• /progress — черновая статистика"
    )

@router.message(Command("today"))
async def cmd_today(message: Message):
    u = get_user(message.chat.id); tz = u.get("tz", TIMEZONE_DEFAULT)
    day = weekday_key(datetime.now(pytz.timezone(tz)), tz)
    tasks = RAW_SCHEDULE.get(day, [])
    if not tasks:
        await message.answer("На сегодня задач нет.")
        return
    items = "\n".join([f"{t['time']} — {t['text']}" for t in tasks])
    await message.answer(f"🗓 <b>Сегодня ({day.capitalize()})</b>\n{items}")

@router.message(Command("week"))
async def cmd_week(message: Message):
    u = get_user(message.chat.id)
    w = int(u.get("week", 1))
    await message.answer(f"📅 <b>Неделя {w}</b>\nФокус: {WEEK_FOCUS.get(w,'Идём по плану.')}")

@router.message(Command("setweek"))
async def cmd_setweek(message: Message, command: CommandObject):
    try:
        w = int((command.args or "").strip())
    except ValueError:
        await message.answer("Укажи номер недели: 1..4. Пример: /setweek 2"); return
    if w not in (1,2,3,4):
        await message.answer("Номер недели должен быть 1..4"); return
    upsert_user(message.chat.id, {"week": w})
    await message.answer(f"Готово. Неделя {w}: {WEEK_FOCUS[w]}")

@router.message(Command("settimezone"))
async def cmd_settimezone(message: Message, command: CommandObject):
    tz = (command.args or "").strip()
    if not tz:
        await message.answer("Пример: /settimezone Europe/Chisinau"); return
    try:
        _ = pytz.timezone(tz)
    except Exception:
        await message.answer("Невалидная таймзона. Примеры: Europe/Chisinau, Europe/Kyiv, Europe/Moscow"); return
    upsert_user(message.chat.id, {"tz": tz})
    schedule_day_jobs_for_user(message.chat.id, tz)
    await message.answer(f"Таймзона обновлена на {tz}. Расписание пересобрано ✅")

@router.message(Command("toggle_ai"))
async def cmd_toggle_ai(message: Message):
    u = get_user(message.chat.id)
    curr = bool(u.get("use_ai", 1))
    upsert_user(message.chat.id, {"use_ai": 0 if curr else 1})
    await message.answer(f"ИИ-коуч {'выключен' if curr else 'включён'}.")

@router.message(Command("ask"))
async def cmd_ask(message: Message, command: CommandObject):
    u = get_user(message.chat.id)
    if not bool(u.get("use_ai", 1)):
        await message.answer("ИИ сейчас выключен. Включи /toggle_ai"); return
    q = (command.args or "").strip()
    if not q:
        await message.answer("Спроси что-нибудь: /ask как быстрее запомнить материал?"); return
    tz = u.get("tz", TIMEZONE_DEFAULT)
    day = weekday_key(datetime.now(pytz.timezone(tz)), tz)
    focus = WEEK_FOCUS.get(int(u.get("week", 1)), "Идём по плану.")
    reply = ai_coach_reply(q, day, focus, tz)
    await message.answer(reply)

@router.message(Command("progress"))
async def cmd_progress(message: Message):
    await message.answer("Прогресс пока считаем по напоминаниям. Позже добавим /done и проценты.")

@router.message()
async def any_text(message: Message):
    await message.answer("Команды: /today, /week, /setweek, /settimezone, /ask, /toggle_ai, /progress")

# ---------- scheduler & app
from fastapi import FastAPI, Request
from aiogram.types import Update as TgUpdate
app = FastAPI()

@app.get("/health")
async def health(): return {"ok": True}

@app.post(f"/webhook/{WEBHOOK_SECRET}")
async def telegram_webhook(request: Request):
    data = await request.json()
    update = TgUpdate.model_validate(data)
    await dp.feed_update(bot, update)
    return {"ok": True}

def bootstrap_scheduler():
    if not scheduler.running:
        scheduler.start()
    scheduler.add_job(reschedule_all_users, CronTrigger(hour=0, minute=5, timezone="UTC"),
                      id="rebuild_jobs_daily", replace_existing=True)
    reschedule_all_users()

async def set_webhook_if_needed():
    if MODE == "webhook":
        base = PUBLIC_URL
        if base:
            await bot.set_webhook(url=f"{base}/webhook/{WEBHOOK_SECRET}")

async def on_startup():
    init_db()
    dp.include_router(router)
    bootstrap_scheduler()
    await set_webhook_if_needed()

async def run_polling():
    await on_startup()
    print("Bot polling started ✅")
    await dp.start_polling(bot)

def run_uvicorn():
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

if __name__ == "__main__":
    if MODE == "webhook":
        asyncio.run(on_startup())
        run_uvicorn()
    else:
        asyncio.run(run_polling())
