"""Diff engine tests."""

from gws_directory_watch.config import DetectConfig
from gws_directory_watch.diff import diff_users
from gws_directory_watch.models import ChangeKind, DirectoryUser


def _user(
    user_id: str,
    email: str,
    *,
    title: str = "",
    name: str = "",
    manager: str = "",
) -> DirectoryUser:
    return DirectoryUser(
        id=user_id,
        primary_email=email,
        full_name=name or email.split("@")[0],
        org_unit="/",
        suspended=False,
        title=title,
        manager=manager,
    )


def test_detects_adds_and_removes():
    previous = {
        "1": _user("1", "a@example.com", manager="Boss"),
        "2": _user("2", "b@example.com"),
    }
    current = {
        "2": _user("2", "b@example.com"),
        "3": _user("3", "c@example.com"),
    }
    result = diff_users(previous, current, DetectConfig())
    assert [c.user.id for c in result.added] == ["3"]
    assert [c.user.id for c in result.removed] == ["1"]
    assert result.removed[0].user.manager == "Boss"
    assert result.title_changed == []
    assert result.manager_changed == []


def test_email_rename_same_id_is_not_add_remove():
    previous = {"1": _user("1", "old@example.com")}
    current = {"1": _user("1", "new@example.com")}
    result = diff_users(previous, current, DetectConfig())
    assert not result.has_changes


def test_title_change_can_be_disabled():
    previous = {"1": _user("1", "a@example.com", title="Engineer")}
    current = {"1": _user("1", "a@example.com", title="Senior Engineer")}
    result = diff_users(previous, current, DetectConfig(title_changes=False))
    assert result.title_changed == []


def test_title_change_when_enabled():
    previous = {"1": _user("1", "a@example.com", title="Engineer")}
    current = {"1": _user("1", "a@example.com", title="Senior Engineer")}
    result = diff_users(previous, current, DetectConfig(title_changes=True))
    assert len(result.title_changed) == 1
    assert result.title_changed[0].kind == ChangeKind.TITLE_CHANGED
    assert result.title_changed[0].previous is not None
    assert result.title_changed[0].previous.title == "Engineer"


def test_manager_change_reports_old_and_new():
    previous = {"1": _user("1", "a@example.com", manager="Old Boss")}
    current = {"1": _user("1", "a@example.com", manager="New Boss")}
    result = diff_users(previous, current, DetectConfig())
    assert len(result.manager_changed) == 1
    change = result.manager_changed[0]
    assert change.kind == ChangeKind.MANAGER_CHANGED
    assert change.previous is not None
    assert change.previous.manager == "Old Boss"
    assert change.user.manager == "New Boss"
