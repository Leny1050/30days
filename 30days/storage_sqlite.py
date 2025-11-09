import sqlite3
from typing import Dict, Any, Optional, List
from pathlib import Path

DB_PATH = Path("data.db")

def _get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("""    CREATE TABLE IF NOT EXISTS users(
        chat_id INTEGER PRIMARY KEY,
        tz TEXT DEFAULT 'Europe/Chisinau',
        week INTEGER DEFAULT 1,
        use_ai INTEGER DEFAULT 1,
        first_name TEXT,
        started_at TEXT
    );
""")
    cur.execute("""    CREATE TABLE IF NOT EXISTS logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        stamp TEXT
    );
""")
    conn.commit()
    conn.close()

def upsert_user(chat_id: int, data: Dict[str, Any]) -> None:
    u = get_user(chat_id)
    fields = ["tz","week","use_ai","first_name","started_at"]
    if u is None:
        vals = {k: data.get(k) for k in fields}
        conn=_get_conn(); cur=conn.cursor()
        cur.execute("INSERT INTO users(chat_id, tz, week, use_ai, first_name, started_at) VALUES(?,?,?,?,?,?)",
                    (chat_id, vals.get("tz","Europe/Chisinau"), int(vals.get("week",1)),
                     1 if vals.get("use_ai",1) else 0, vals.get("first_name"), vals.get("started_at")))
        conn.commit(); conn.close()
    else:
        sets=[]; params=[]
        for k in fields:
            if k in data:
                sets.append(f"{k}=?")
                v = data[k]
                if k=="use_ai": v = 1 if v else 0
                params.append(v)
        if sets:
            params += [chat_id]
            conn=_get_conn(); cur=conn.cursor()
            cur.execute(f"UPDATE users SET {', '.join(sets)} WHERE chat_id=?", params)
            conn.commit(); conn.close()

def get_user(chat_id: int) -> Optional[Dict[str, Any]]:
    conn=_get_conn(); cur=conn.cursor()
    cur.execute("SELECT * FROM users WHERE chat_id=?", (chat_id,))
    row=cur.fetchone(); conn.close()
    return dict(row) if row else None

def list_users() -> List[Dict[str, Any]]:
    conn=_get_conn(); cur=conn.cursor()
    cur.execute("SELECT * FROM users")
    rows=cur.fetchall(); conn.close()
    return [dict(r) for r in rows]

def log_sent(chat_id: int, stamp: str) -> None:
    conn=_get_conn(); cur=conn.cursor()
    cur.execute("INSERT INTO logs(chat_id, stamp) VALUES(?,?)", (chat_id, stamp))
    conn.commit(); conn.close()

def was_sent(chat_id: int, stamp: str) -> bool:
    conn=_get_conn(); cur=conn.cursor()
    cur.execute("SELECT 1 FROM logs WHERE chat_id=? AND stamp=? LIMIT 1", (chat_id, stamp))
    ok = cur.fetchone() is not None
    conn.close()
    return ok
