# Telegram Reminder Bot (Render, Webhook, SQLite, g4f)

## Быстрый старт локально
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # заполни TELEGRAM_BOT_TOKEN
python main.py           # локально лучше MODE=polling в .env
```

## Деплой на Render (рекомендовано)
1. Залей эту папку в GitHub (как есть, вместе с `render.yaml`).
2. На Render → **New → Web Service → Build from GitHub** → выбери репозиторий.
3. В разделе **Environment** добавь переменные:
   - `TELEGRAM_BOT_TOKEN` — токен бота от @BotFather (required)
   - `TIMEZONE=Europe/Chisinau`
   - `MODE=webhook`
   - `USE_G4F=true`
   - `WEBHOOK_SECRET=super-secret-path`
4. Нажми **Create Web Service**. После старта бот сам поставит вебхук на `RENDER_EXTERNAL_URL`.
5. В Telegram напиши боту `/start`, затем `/today`.

## Команды бота
- `/today` — план на сегодня
- `/week` — текущая неделя и её фокус
- `/setweek 1..4` — выбрать неделю
- `/settimezone Europe/Chisinau` — таймзона
- `/ask <вопрос>` — ИИ-коуч (g4f)
- `/toggle_ai` — включить/выключить ИИ
- `/progress` — черновая статистика

## Файлы
- `main.py` — логика бота + вебхук + планировщик
- `storage_sqlite.py` — SQLite-база (users, logs)
- `ai_module.py` — интеграция g4f
- `schedule.json` — твои напоминания
- `render.yaml` — конфиг деплоя для Render
- `requirements.txt` — зависимости
- `.env.example` — пример локальных переменных

## Примечания
- На бесплатном плане Render данные SQLite сохраняются между рестартами, но могут потеряться при пересоздании инстанса. Для надёжности потом можно перейти на PostgreSQL.
- Если `g4f` не ставится, замени его на просто `g4f` без версии в `requirements.txt`.
