import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "chat_history.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_chat_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def save_message(room_id, role, content):
    if not isinstance(room_id, str) or not room_id.strip():
        raise ValueError("room_id 不可以是空值。")

    if role not in ("user", "assistant"):
        raise ValueError("不支援的訊息角色。")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("訊息內容不可以是空值。")

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO chat_messages (room_id, role, content)
            VALUES (?, ?, ?)
            """,
            (room_id, role, content)
        )


def load_messages(room_id):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT role, content
            FROM chat_messages
            WHERE room_id = ?
            ORDER BY id ASC
            """,
            (room_id,)
        ).fetchall()

    return [
        {
            "role": row["role"],
            "content": row["content"]
        }
        for row in rows
    ]


def clear_messages(room_id):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM chat_messages WHERE room_id = ?",
            (room_id,)
        )
