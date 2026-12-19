"""Exactly-once delivery claims, backed by SQLite.

GitHub webhooks are at-least-once: the same X-GitHub-Delivery can arrive
twice. The first claim wins; every later claim of the same delivery is a
duplicate and must not re-run (or re-charge) the action.
"""
from __future__ import annotations

import sqlite3
import threading
import time


class DeliveryStore:
    def __init__(self, path: str = ":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._conn:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS deliveries ("
                " delivery_id TEXT PRIMARY KEY, claimed_at INTEGER NOT NULL)"
            )

    def claim(self, delivery_id: str) -> bool:
        """Return True exactly once per delivery_id, False for duplicates."""
        if not delivery_id:
            raise ValueError("delivery_id is required")
        with self._lock:
            try:
                with self._conn:
                    self._conn.execute(
                        "INSERT INTO deliveries (delivery_id, claimed_at) VALUES (?, ?)",
                        (delivery_id, int(time.time())),
                    )
                return True
            except sqlite3.IntegrityError:
                return False

    def seen(self, delivery_id: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM deliveries WHERE delivery_id = ?", (delivery_id,)
            ).fetchone()
        return row is not None
