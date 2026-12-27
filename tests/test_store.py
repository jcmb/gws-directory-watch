"""SQLite store tests."""

from pathlib import Path

from gws_directory_watch.models import DirectoryUser
from gws_directory_watch.store import SnapshotStore


def test_replace_and_load(tmp_path: Path):
    db = tmp_path / "snapshot.db"
    user = DirectoryUser(
        id="abc",
        primary_email="a@example.com",
        full_name="A User",
        org_unit="/",
        suspended=False,
        title="Title",
        manager="Boss",
    )
    with SnapshotStore(db) as store:
        store.replace_users({"abc": user})
        loaded = store.load_users()
    assert loaded["abc"] == user


def test_migrates_manager_column(tmp_path: Path):
    db = tmp_path / "legacy.db"
    import sqlite3

    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE users (
            id TEXT PRIMARY KEY,
            primary_email TEXT NOT NULL,
            full_name TEXT NOT NULL DEFAULT '',
            org_unit TEXT NOT NULL DEFAULT '',
            suspended INTEGER NOT NULL DEFAULT 0,
            title TEXT NOT NULL DEFAULT '',
            seen_at TEXT NOT NULL
        );
        CREATE TABLE runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            user_count INTEGER,
            added_count INTEGER,
            removed_count INTEGER,
            title_changed_count INTEGER,
            status TEXT NOT NULL,
            error TEXT
        );
        """
    )
    conn.execute(
        "INSERT INTO users VALUES ('1','a@example.com','A','/',0,'T','2020-01-01T00:00:00+00:00')"
    )
    conn.commit()
    conn.close()

    with SnapshotStore(db) as store:
        users = store.load_users()
        assert users["1"].manager == ""
        store.replace_users(
            {
                "1": DirectoryUser(
                    id="1",
                    primary_email="a@example.com",
                    full_name="A",
                    org_unit="/",
                    suspended=False,
                    title="T",
                    manager="Boss",
                )
            }
        )
        assert store.load_users()["1"].manager == "Boss"
