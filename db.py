# database/db.py — работа с SQLite базой данных

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "bot_data.db"))


def get_connection():
    """Возвращает соединение с базой данных."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Инициализация базы данных — создание таблиц."""
    conn = get_connection()
    cursor = conn.cursor()

    # Таблица рабочих дней
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS work_days (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT UNIQUE NOT NULL,       -- формат YYYY-MM-DD
            is_closed INTEGER DEFAULT 0      -- 1 = день закрыт
        )
    """)

    # Таблица временных слотов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS time_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,              -- формат YYYY-MM-DD
            time TEXT NOT NULL,             -- формат HH:MM
            is_booked INTEGER DEFAULT 0,    -- 1 = забронировано
            UNIQUE(date, time)
        )
    """)

    # Таблица записей клиентов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            date TEXT NOT NULL,             -- формат YYYY-MM-DD
            time TEXT NOT NULL,             -- формат HH:MM
            created_at TEXT NOT NULL,
            reminder_job_id TEXT            -- ID задачи APScheduler
        )
    """)

    conn.commit()
    conn.close()


# ─── Работа с рабочими днями ───────────────────────────────────────────────

def add_work_day(date: str) -> bool:
    """Добавляет рабочий день. Возвращает True если успешно."""
    conn = get_connection()
    try:
        conn.execute("INSERT OR IGNORE INTO work_days (date) VALUES (?)", (date,))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def close_day(date: str) -> bool:
    """Закрывает рабочий день (делает недоступным)."""
    conn = get_connection()
    try:
        conn.execute("UPDATE work_days SET is_closed = 1 WHERE date = ?", (date,))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def open_day(date: str) -> bool:
    """Открывает ранее закрытый день."""
    conn = get_connection()
    try:
        conn.execute("UPDATE work_days SET is_closed = 0 WHERE date = ?", (date,))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def get_available_days() -> list:
    """Возвращает список доступных (не закрытых) рабочих дней."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT date FROM work_days WHERE is_closed = 0 ORDER BY date"
    ).fetchall()
    conn.close()
    return [row["date"] for row in rows]


def get_all_work_days() -> list:
    """Возвращает все рабочие дни (включая закрытые)."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM work_days ORDER BY date").fetchall()
    conn.close()
    return rows


def is_day_closed(date: str) -> bool:
    conn = get_connection()
    row = conn.execute("SELECT is_closed FROM work_days WHERE date = ?", (date,)).fetchone()
    conn.close()
    return bool(row and row["is_closed"])


# ─── Работа со слотами ────────────────────────────────────────────────────

def add_slot(date: str, time: str) -> bool:
    """Добавляет временной слот для указанной даты."""
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO time_slots (date, time) VALUES (?, ?)",
            (date, time)
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def remove_slot(date: str, time: str) -> bool:
    """Удаляет незабронированный слот."""
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM time_slots WHERE date = ? AND time = ? AND is_booked = 0",
            (date, time)
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def get_free_slots(date: str) -> list:
    """Возвращает свободные (не забронированные) слоты для даты."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT time FROM time_slots WHERE date = ? AND is_booked = 0 ORDER BY time",
        (date,)
    ).fetchall()
    conn.close()
    return [row["time"] for row in rows]


def get_all_slots(date: str) -> list:
    """Возвращает все слоты (для админа)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM time_slots WHERE date = ? ORDER BY time",
        (date,)
    ).fetchall()
    conn.close()
    return rows


def book_slot(date: str, time: str) -> bool:
    """Бронирует слот."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE time_slots SET is_booked = 1 WHERE date = ? AND time = ? AND is_booked = 0",
            (date, time)
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def free_slot(date: str, time: str) -> bool:
    """Освобождает забронированный слот."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE time_slots SET is_booked = 0 WHERE date = ? AND time = ?",
            (date, time)
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


# ─── Работа с записями ────────────────────────────────────────────────────

def create_booking(user_id: int, username: str, name: str, phone: str,
                   date: str, time: str, reminder_job_id: str = None) -> int:
    """Создаёт запись. Возвращает ID записи."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO bookings (user_id, username, name, phone, date, time, created_at, reminder_job_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, username, name, phone, date, time,
         datetime.now().strftime("%Y-%m-%d %H:%M"), reminder_job_id)
    )
    booking_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return booking_id


def get_user_booking(user_id: int):
    """Возвращает активную запись пользователя (если есть)."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,)
    ).fetchone()
    conn.close()
    return row


def get_booking_by_id(booking_id: int):
    """Возвращает запись по ID."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    conn.close()
    return row


def get_bookings_for_date(date: str) -> list:
    """Возвращает все записи на дату."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM bookings WHERE date = ? ORDER BY time",
        (date,)
    ).fetchall()
    conn.close()
    return rows


def delete_booking(booking_id: int) -> str:
    """Удаляет запись. Возвращает reminder_job_id для отмены задачи."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if row:
        job_id = row["reminder_job_id"]
        conn.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        conn.commit()
        conn.close()
        return job_id
    conn.close()
    return None


def delete_booking_by_user(user_id: int) -> dict:
    """Удаляет запись пользователя. Возвращает данные удалённой записи."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,)
    ).fetchone()
    if row:
        conn.execute("DELETE FROM bookings WHERE id = ?", (row["id"],))
        conn.commit()
        conn.close()
        return dict(row)
    conn.close()
    return None


def get_all_bookings() -> list:
    """Возвращает все записи."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM bookings ORDER BY date, time").fetchall()
    conn.close()
    return rows


def update_reminder_job_id(booking_id: int, job_id: str):
    """Обновляет ID задачи напоминания для записи."""
    conn = get_connection()
    conn.execute(
        "UPDATE bookings SET reminder_job_id = ? WHERE id = ?",
        (job_id, booking_id)
    )
    conn.commit()
    conn.close()
