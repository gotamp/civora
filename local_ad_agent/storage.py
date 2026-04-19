import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional

from .config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Storage:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.lock = Lock()
        self._rotation_index: Dict[str, int] = {}
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS devices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    location TEXT NOT NULL,
                    tags_csv TEXT NOT NULL,
                    last_heartbeat_at TEXT
                );

                CREATE TABLE IF NOT EXISTS ads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    media_url TEXT NOT NULL,
                    duration_sec INTEGER NOT NULL,
                    start_at TEXT NOT NULL,
                    end_at TEXT NOT NULL,
                    target_tags_csv TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS impressions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ad_id INTEGER NOT NULL,
                    device_id TEXT NOT NULL,
                    displayed_at TEXT NOT NULL,
                    FOREIGN KEY(ad_id) REFERENCES ads(id)
                );
                """
            )

    def register_device(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        device_id = payload["device_id"]
        tags = payload.get("tags", [])
        tags_csv = ",".join(sorted(set(tags)))

        with self.lock, self._conn() as conn:
            conn.execute(
                """
                INSERT INTO devices (device_id, name, location, tags_csv, last_heartbeat_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    name=excluded.name,
                    location=excluded.location,
                    tags_csv=excluded.tags_csv
                """,
                (
                    device_id,
                    payload["name"],
                    payload["location"],
                    tags_csv,
                    utc_now_iso(),
                ),
            )
            row = conn.execute(
                "SELECT * FROM devices WHERE device_id = ?", (device_id,)
            ).fetchone()
            return dict(row)

    def heartbeat(self, device_id: str) -> Optional[Dict[str, Any]]:
        with self.lock, self._conn() as conn:
            conn.execute(
                "UPDATE devices SET last_heartbeat_at = ? WHERE device_id = ?",
                (utc_now_iso(), device_id),
            )
            row = conn.execute(
                "SELECT * FROM devices WHERE device_id = ?", (device_id,)
            ).fetchone()
            return dict(row) if row else None

    def create_ad(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        target_tags = payload.get("target_tags", [])
        tags_csv = ",".join(sorted(set(target_tags)))
        created_at = utc_now_iso()

        with self.lock, self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO ads (name, media_url, duration_sec, start_at, end_at, target_tags_csv, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["name"],
                    payload["media_url"],
                    payload["duration_sec"],
                    payload["start_at"],
                    payload["end_at"],
                    tags_csv,
                    created_at,
                ),
            )
            ad_id = cur.lastrowid
            row = conn.execute("SELECT * FROM ads WHERE id = ?", (ad_id,)).fetchone()
            return dict(row)

    def list_ads(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM ads ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def list_devices(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM devices ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def _active_ads(self, now_iso: str) -> List[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                """
                SELECT * FROM ads
                WHERE start_at <= ? AND end_at >= ?
                ORDER BY id ASC
                """,
                (now_iso, now_iso),
            ).fetchall()

    def _device(self, device_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM devices WHERE device_id = ?", (device_id,)
            ).fetchone()
            return dict(row) if row else None

    def next_ad_for_device(self, device_id: str) -> Optional[Dict[str, Any]]:
        device = self._device(device_id)
        if not device:
            return None

        now_iso = utc_now_iso()
        all_active = self._active_ads(now_iso)
        if not all_active:
            return None

        device_tags = set(filter(None, device["tags_csv"].split(",")))
        eligible: List[Dict[str, Any]] = []

        for row in all_active:
            ad = dict(row)
            target_tags = set(filter(None, ad["target_tags_csv"].split(",")))
            if not target_tags or target_tags.intersection(device_tags):
                eligible.append(ad)

        if not eligible:
            return None

        with self.lock:
            idx = self._rotation_index.get(device_id, 0)
            selected = eligible[idx % len(eligible)]
            self._rotation_index[device_id] = idx + 1
            return selected

    def track_impression(self, ad_id: int, device_id: str, displayed_at: str) -> None:
        with self.lock, self._conn() as conn:
            conn.execute(
                "INSERT INTO impressions (ad_id, device_id, displayed_at) VALUES (?, ?, ?)",
                (ad_id, device_id, displayed_at),
            )

    def metrics_summary(self) -> Dict[str, Any]:
        with self._conn() as conn:
            devices = conn.execute("SELECT COUNT(*) AS c FROM devices").fetchone()["c"]
            ads = conn.execute("SELECT COUNT(*) AS c FROM ads").fetchone()["c"]
            impressions = conn.execute("SELECT COUNT(*) AS c FROM impressions").fetchone()["c"]
            by_ad = conn.execute(
                """
                SELECT ads.id, ads.name, COUNT(impressions.id) AS impressions
                FROM ads
                LEFT JOIN impressions ON impressions.ad_id = ads.id
                GROUP BY ads.id, ads.name
                ORDER BY impressions DESC
                """
            ).fetchall()

        return {
            "devices": devices,
            "ads": ads,
            "impressions": impressions,
            "impressions_by_ad": [dict(r) for r in by_ad],
        }
