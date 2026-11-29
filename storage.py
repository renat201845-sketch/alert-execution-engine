import json
import sqlite3
from pathlib import Path
from typing import Any

from models import AlertEvent, Observation

class EngineStorage:
    def __init__(self, db_path: Path | str = "engine.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS observations (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source TEXT NOT NULL,
                        metric TEXT NOT NULL,
                        value REAL NOT NULL,
                        timestamp REAL NOT NULL,
                        meta_json TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS rule_states (
                        rule_id TEXT PRIMARY KEY,
                        streak INTEGER NOT NULL DEFAULT 0,
                        is_active INTEGER NOT NULL DEFAULT 0,
                        last_alert_at REAL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS alert_log (
                        event_id TEXT PRIMARY KEY,
                        rule_id TEXT NOT NULL,
                        severity TEXT NOT NULL,
                        value REAL NOT NULL,
                        threshold REAL NOT NULL,
                        triggered_at REAL NOT NULL,
                        message TEXT NOT NULL,
                        delivery_status TEXT NOT NULL,
                        attempts INTEGER NOT NULL DEFAULT 0
                    )
                    """
                )
        finally:
            conn.close()

    def record_observation(self, obs: Observation) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO observations (source, metric, value, timestamp, meta_json)
                    VALUES (?, ?, ?, ?, ?)
                    """
                    ,
                    (obs.source, obs.metric, obs.value, obs.timestamp, json.dumps(obs.meta, ensure_ascii=False)),
                )
        finally:
            conn.close()

    def recent_values(self, source: str, metric: str, limit: int) -> list[float]:
        safe_limit = max(1, int(limit))
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT value FROM observations
                WHERE source = ? AND metric = ?
                ORDER BY id DESC
                LIMIT ?
                """
                ,
                (source, metric, safe_limit),
            ).fetchall()
        finally:
            conn.close()
        return [float(r["value"]) for r in reversed(rows)]

    def get_rule_state(self, rule_id: str) -> dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT rule_id, streak, is_active, last_alert_at FROM rule_states WHERE rule_id = ?",
                (rule_id,),
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            return {"rule_id": rule_id, "streak": 0, "is_active": 0, "last_alert_at": None}
        return dict(row)

    def save_rule_state(self, rule_id: str, streak: int, is_active: int, last_alert_at: float | None) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO rule_states (rule_id, streak, is_active, last_alert_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(rule_id) DO UPDATE SET
                        streak = excluded.streak,
                        is_active = excluded.is_active,
                        last_alert_at = excluded.last_alert_at
                    """
                    ,
                    (rule_id, streak, is_active, last_alert_at),
                )
        finally:
            conn.close()

    def has_event(self, event_id: str) -> bool:
        conn = self._connect()
        try:
            row = conn.execute("SELECT 1 FROM alert_log WHERE event_id = ?", (event_id,)).fetchone()
        finally:
            conn.close()
        return row is not None

    def save_delivery(self, event: AlertEvent, status: str, attempts: int) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO alert_log
                        (event_id, rule_id, severity, value, threshold, triggered_at, message, delivery_status, attempts)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(event_id) DO UPDATE SET
                        delivery_status = excluded.delivery_status,
                        attempts = excluded.attempts
                    """
                    ,
                    (
                        event.event_id,
                        event.rule_id,
                        event.severity,
                        event.value,
                        event.threshold,
                        event.triggered_at,
                        event.message,
                        status,
                        attempts,
                    ),
                )
        finally:
            conn.close()

    def list_alerts(self, limit: int = 20) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT event_id, rule_id, severity, value, threshold, triggered_at, message, delivery_status, attempts
                FROM alert_log
                ORDER BY triggered_at DESC
                LIMIT ?
                """
                ,
                (max(1, int(limit)),),
            ).fetchall()
        finally:
            conn.close()
        return [dict(r) for r in rows]

    def close(self) -> None:
        pass