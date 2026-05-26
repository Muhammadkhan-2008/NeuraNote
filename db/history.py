"""
Persistent storage using SQLite.
- Chat history (sessions + messages)
- Quiz results / scores
- No external service needed — pure stdlib sqlite3
"""
import sqlite3
import json
import time
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import DB_PATH


def _conn():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    """Create tables if they don't exist yet."""
    con = _conn()
    cur = con.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            title     TEXT    DEFAULT 'New Chat',
            created   INTEGER DEFAULT (strftime('%s','now')),
            updated   INTEGER DEFAULT (strftime('%s','now'))
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER REFERENCES chat_sessions(id) ON DELETE CASCADE,
            role       TEXT,          -- 'user' or 'assistant'
            content    TEXT,
            sources    TEXT,          -- JSON array
            ts         INTEGER DEFAULT (strftime('%s','now'))
        );

        CREATE TABLE IF NOT EXISTS quiz_results (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            topic      TEXT,
            score      INTEGER,
            total      INTEGER,
            difficulty TEXT,
            ts         INTEGER DEFAULT (strftime('%s','now'))
        );
    """)
    con.commit()
    con.close()


# ─── CHAT ─────────────────────────────────────────────────────────────────────

def create_session(title: str = "New Chat") -> int:
    con = _conn()
    cur = con.execute("INSERT INTO chat_sessions (title) VALUES (?)", (title,))
    sid = cur.lastrowid
    con.commit()
    con.close()
    return sid


def rename_session(session_id: int, title: str):
    con = _conn()
    con.execute("UPDATE chat_sessions SET title=?, updated=strftime('%s','now') WHERE id=?",
                (title, session_id))
    con.commit()
    con.close()


def delete_session(session_id: int):
    con = _conn()
    con.execute("DELETE FROM chat_sessions WHERE id=?", (session_id,))
    con.commit()
    con.close()


def list_sessions() -> list:
    """Return sessions newest-first."""
    con = _conn()
    rows = con.execute(
        "SELECT id, title, created, updated FROM chat_sessions ORDER BY updated DESC"
    ).fetchall()
    con.close()
    return [dict(r) for r in rows]


def add_message(session_id: int, role: str, content: str, sources: list = None):
    sources_json = json.dumps(sources or [])
    con = _conn()
    con.execute(
        "INSERT INTO chat_messages (session_id, role, content, sources) VALUES (?,?,?,?)",
        (session_id, role, content, sources_json)
    )
    con.execute("UPDATE chat_sessions SET updated=strftime('%s','now') WHERE id=?", (session_id,))
    con.commit()
    con.close()


def get_messages(session_id: int) -> list:
    con = _conn()
    rows = con.execute(
        "SELECT role, content, sources, ts FROM chat_messages WHERE session_id=? ORDER BY ts",
        (session_id,)
    ).fetchall()
    con.close()
    result = []
    for r in rows:
        result.append({
            "role":    r["role"],
            "content": r["content"],
            "sources": json.loads(r["sources"]),
            "ts":      r["ts"],
        })
    return result


def load_chat_history(session_id: int) -> list:
    """Return history in the format app.py uses: [{user, assistant, sources}]"""
    msgs = get_messages(session_id)
    history = []
    i = 0
    while i < len(msgs) - 1:
        if msgs[i]["role"] == "user" and msgs[i+1]["role"] == "assistant":
            history.append({
                "user":      msgs[i]["content"],
                "assistant": msgs[i+1]["content"],
                "sources":   msgs[i+1]["sources"],
            })
            i += 2
        else:
            i += 1
    return history


# ─── QUIZ RESULTS ──────────────────────────────────────────────────────────────

def save_quiz_result(topic: str, score: int, total: int, difficulty: str = "medium"):
    con = _conn()
    con.execute(
        "INSERT INTO quiz_results (topic, score, total, difficulty) VALUES (?,?,?,?)",
        (topic or "General", score, total, difficulty)
    )
    con.commit()
    con.close()


def get_quiz_stats() -> list:
    """Return all quiz results newest-first."""
    con = _conn()
    rows = con.execute(
        "SELECT topic, score, total, difficulty, ts FROM quiz_results ORDER BY ts DESC LIMIT 50"
    ).fetchall()
    con.close()
    return [dict(r) for r in rows]


# Initialise tables on import
init_db()
