"""SQLite history of sensor readings. This is the data source for the Phase 2 AI work."""
import os
import sqlite3
import threading
from contextlib import closing
from datetime import datetime

import config as cfg

_write_lock = threading.Lock()

_COLUMNS = ("temperature_c", "humidity_percent", "motion", "smoke_adc", "smoke",
            "light", "fan_on", "buzzer_on")


def _connect():
    conn = sqlite3.connect(cfg.DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


def init():
    os.makedirs(os.path.dirname(cfg.DB_PATH) or ".", exist_ok=True)
    with closing(_connect()) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS readings (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   ts TEXT NOT NULL,
                   temperature_c REAL, humidity_percent REAL,
                   motion INTEGER, smoke_adc INTEGER, smoke INTEGER,
                   light INTEGER, fan_on INTEGER, buzzer_on INTEGER)"""
        )
        conn.commit()


def log_snapshot(data):
    values = [None if data.get(c) is None else (int(data[c]) if isinstance(data[c], bool) else data[c])
              for c in _COLUMNS]
    with _write_lock, closing(_connect()) as conn:
        conn.execute(
            f"INSERT INTO readings (ts, {', '.join(_COLUMNS)}) VALUES (?, {', '.join('?' * len(_COLUMNS))})",
            [datetime.now().astimezone().isoformat(timespec="seconds"), *values],
        )
        conn.commit()


def history(limit=100):
    """Most recent rows, oldest first."""
    limit = max(1, min(int(limit), 5000))
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT * FROM readings ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in reversed(rows)]
