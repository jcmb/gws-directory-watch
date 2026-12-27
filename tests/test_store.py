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
    )
    with SnapshotStore(db) as store:
        store.replace_users({"abc": user})
        loaded = store.load_users()
    assert loaded["abc"] == user
