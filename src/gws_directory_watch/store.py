"""SQLite snapshot store."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from gws_directory_watch.models import DirectoryUser

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    primary_email TEXT NOT NULL,
    full_name TEXT NOT NULL DEFAULT '',
    org_unit TEXT NOT NULL DEFAULT '',
    suspended INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL DEFAULT '',
    manager TEXT NOT NULL DEFAULT '',
    seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    user_count INTEGER,
    added_count INTEGER,
    removed_count INTEGER,
    title_changed_count INTEGER,
    manager_changed_count INTEGER,
    status TEXT NOT NULL,
    error TEXT
);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class SnapshotStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self) -> None:
        user_cols = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "manager" not in user_cols:
            self._conn.execute(
                "ALTER TABLE users ADD COLUMN manager TEXT NOT NULL DEFAULT ''"
            )

        run_cols = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(runs)").fetchall()
        }
        if "manager_changed_count" not in run_cols:
            self._conn.execute(
                "ALTER TABLE runs ADD COLUMN manager_changed_count INTEGER"
            )

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> SnapshotStore:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def load_users(self) -> dict[str, DirectoryUser]:
        rows = self._conn.execute(
            """
            SELECT id, primary_email, full_name, org_unit, suspended, title, manager
            FROM users
            """
        ).fetchall()
        users: dict[str, DirectoryUser] = {}
        for row in rows:
            users[row["id"]] = DirectoryUser(
                id=row["id"],
                primary_email=row["primary_email"],
                full_name=row["full_name"] or "",
                org_unit=row["org_unit"] or "",
                suspended=bool(row["suspended"]),
                title=row["title"] or "",
                manager=row["manager"] or "",
            )
        return users

    def replace_users(self, users: dict[str, DirectoryUser]) -> None:
        seen_at = _utc_now()
        self._conn.execute("DELETE FROM users")
        self._conn.executemany(
            """
            INSERT INTO users (
                id, primary_email, full_name, org_unit, suspended, title, manager, seen_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    u.id,
                    u.primary_email,
                    u.full_name,
                    u.org_unit,
                    1 if u.suspended else 0,
                    u.title,
                    u.manager,
                    seen_at,
                )
                for u in users.values()
            ],
        )
        self._conn.commit()

    def start_run(self) -> int:
        cur = self._conn.execute(
            "INSERT INTO runs (started_at, status) VALUES (?, ?)",
            (_utc_now(), "running"),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def finish_run(
        self,
        run_id: int,
        *,
        user_count: int,
        added_count: int,
        removed_count: int,
        title_changed_count: int,
        manager_changed_count: int = 0,
        status: str = "ok",
        error: str | None = None,
    ) -> None:
        self._conn.execute(
            """
            UPDATE runs
            SET finished_at = ?, user_count = ?, added_count = ?, removed_count = ?,
                title_changed_count = ?, manager_changed_count = ?, status = ?, error = ?
            WHERE id = ?
            """,
            (
                _utc_now(),
                user_count,
                added_count,
                removed_count,
                title_changed_count,
                manager_changed_count,
                status,
                error,
                run_id,
            ),
        )
        self._conn.commit()
