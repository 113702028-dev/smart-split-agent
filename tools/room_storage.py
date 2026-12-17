import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "room_data.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_room_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                room_id TEXT PRIMARY KEY,
                data TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def save_room(room_data):
    """把一個房間（含成員與所有消費紀錄）存進資料庫。已存在就更新。"""
    if not isinstance(room_data, dict) or "room_id" not in room_data:
        raise ValueError("房間資料格式不正確。")

    initialize_room_db()

    payload = json.dumps(room_data, ensure_ascii=False)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO rooms (room_id, data, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(room_id) DO UPDATE SET
                data = excluded.data,
                updated_at = CURRENT_TIMESTAMP
            """,
            (room_data["room_id"], payload)
        )


def load_all_rooms():
    """讀出所有房間，回傳 {room_id: room_data} 字典。"""
    initialize_room_db()

    with get_connection() as conn:
        rows = conn.execute(
            "SELECT room_id, data FROM rooms ORDER BY updated_at ASC"
        ).fetchall()

    return {row["room_id"]: json.loads(row["data"]) for row in rows}


def delete_room(room_id):
    initialize_room_db()

    with get_connection() as conn:
        conn.execute("DELETE FROM rooms WHERE room_id = ?", (room_id,))