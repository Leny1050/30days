import os
from datetime import datetime
from typing import Optional
import pytz
from g4f.client import Client

USE_G4F = os.getenv("USE_G4F", "true").lower() == "true"
_client: Optional[Client] = None

def _get_client() -> Client:
    global _client
    if _client is None:
        _client = Client()
    return _client

def ai_coach_reply(prompt: str, weekday: str, week_focus: str, tz: str) -> str:
    if not USE_G4F:
        return "ИИ отключён. Включи USE_G4F=true в .env"
    try:
        now = datetime.now(pytz.timezone(tz)).strftime("%Y-%m-%d %H:%M")
        system_msg = ("Ты — краткий и чёткий коуч. Отвечай по делу, 2–6 предложений, дружелюбно и уверенно. "
                      "Учитывай фокус недели и распорядок. Без воды.")
        content = (f"Дата/время: {now} ({tz})\n"
                   f"День недели: {weekday}\n"
                   f"Фокус недели: {week_focus}\n"
                   f"Запрос пользователя: {prompt}\n"
                   "Дай короткий практичный ответ с конкретным шагом (или двумя), который можно сделать прямо сейчас.")
        resp = _get_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role":"system","content":system_msg},
                      {"role":"user","content":content}],
            temperature=0.6,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        return f"Не удалось получить ответ ИИ ({e}). Попробуй позже."
