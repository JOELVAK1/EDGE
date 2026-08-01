import sqlite3
import os
from datetime import datetime

class LocalStorage:
    def __init__(self, db_path="edge_buffer.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path, timeout=60.0)
        conn.execute("PRAGMA busy_timeout = 60000;")
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS buffer_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    sensor_id TEXT NOT NULL,
                    value REAL NOT NULL,
                    status TEXT NOT NULL,
                    synced INTEGER DEFAULT 0
                )
            ''')
            conn.commit()

    def save_measure(self, sensor_id: str, value: float, status: str) -> int:
        timestamp = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO buffer_data (timestamp, sensor_id, value, status, synced)
                VALUES (?, ?, ?, ?, 0)
            ''', (timestamp, sensor_id, value, status))
            conn.commit()
            return cursor.lastrowid

    def get_unsynced_data(self, limit: int = 50):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, timestamp, sensor_id, value, status
                FROM buffer_data
                WHERE synced = 0
                ORDER BY id ASC
                LIMIT ?
            ''', (limit,))
            return cursor.fetchall()

    def mark_as_synced(self, record_ids: list):
        if not record_ids:
            return
        with self._get_connection() as conn:
            cursor = conn.cursor()
            placeholders = ','.join(['?'] * len(record_ids))
            cursor.execute(f'''
                UPDATE buffer_data
                SET synced = 1
                WHERE id IN ({placeholders})
            ''', record_ids)
            conn.commit()

    def count_pending(self) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM buffer_data WHERE synced = 0')
            res = cursor.fetchone()
            return res[0] if res else 0