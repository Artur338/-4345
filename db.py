import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).parent / "app.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY,
    threshold_distance REAL NOT NULL DEFAULT 35,
    mode TEXT NOT NULL DEFAULT 'auto' CHECK (mode IN ('auto','manual')),
    locked INTEGER NOT NULL DEFAULT 0 CHECK (locked IN (0,1))
);
CREATE TABLE IF NOT EXISTS measurements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    distance REAL NOT NULL,
    angle REAL NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('closed','open'))
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    measurements_id INTEGER NOT NULL,
    message TEXT NOT NULL,
    FOREIGN KEY (measurements_id) REFERENCES measurements(id) ON DELETE CASCADE
);
INSERT OR IGNORE INTO settings (id, threshold_distance, mode) VALUES (1, 35, 'auto');
"""

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():

    with closing(connect()) as conn:
        conn.executescript(SCHEMA)
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(settings)")]
        if "locked" not in cols:
            conn.execute("ALTER TABLE settings ADD COLUMN locked INTEGER NOT NULL DEFAULT 0")
        conn.commit()


def get_settings():
    with closing(connect()) as conn:
        return dict(conn.execute("SELECT * FROM settings WHERE id = 1").fetchone())


def set_setting(field, value):
    if field not in ("threshold_distance", "mode", "locked"):
        raise ValueError(field)
    with closing(connect()) as conn:
        conn.execute(f"UPDATE settings SET {field} = ? WHERE id = 1", (value,))
        conn.commit()


def add_measurement(distance, angle, state, created_at=None):
    with closing(connect()) as conn:
        if created_at:
            cur = conn.execute(
                "INSERT INTO measurements (created_at, distance, angle, state) VALUES (?, ?, ?, ?)",
                (created_at, distance, angle, state))
        else:
            cur = conn.execute(
                "INSERT INTO measurements (distance, angle, state) VALUES (?, ?, ?)",
                (distance, angle, state))
        conn.commit()
        return cur.lastrowid


def add_event(measurements_id, message):
    with closing(connect()) as conn:
        cur = conn.execute("INSERT INTO events (measurements_id, message) VALUES (?, ?)",
                           (measurements_id, message))
        conn.commit()
        return cur.lastrowid


def last_records(limit=50):
    with closing(connect()) as conn:
        rows = conn.execute("""
            SELECT m.id, m.created_at, m.distance, m.angle, m.state,
                   COALESCE(e.message, '') AS message
            FROM measurements m
            LEFT JOIN events e ON e.measurements_id = m.id
            ORDER BY m.id DESC LIMIT ?
        """, (limit,))
        return [dict(r) for r in rows]


def clear_history():
    with closing(connect()) as conn:
        conn.execute("DELETE FROM measurements")
        conn.commit()


def get_stats():
    with closing(connect()) as conn:
        rows = conn.execute("""
            SELECT state, COUNT(*) AS cnt, ROUND(AVG(distance), 1) AS avg_dist,
                   MIN(distance) AS min_dist, MAX(distance) AS max_dist
            FROM measurements GROUP BY state
        """)
        return [dict(r) for r in rows]