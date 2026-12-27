"""Email digest formatting tests."""

from gws_directory_watch.models import ChangeKind, DiffResult, DirectoryUser, UserChange
from gws_directory_watch.report.email_digest import (
    format_html_body,
    format_subject,
    format_text_body,
)


def _change(
    kind: ChangeKind,
    email: str,
    *,
    manager: str = "",
    previous_manager: str | None = None,
) -> UserChange:
    user = DirectoryUser(
        id="1",
        primary_email=email,
        full_name="Ada Lovelace",
        org_unit="/Engineering",
        suspended=False,
        title="Engineer",
        manager=manager,
    )
    previous = None
    if previous_manager is not None:
        previous = DirectoryUser(
            id="1",
            primary_email=email,
            full_name="Ada Lovelace",
            org_unit="/Engineering",
            suspended=False,
            title="Engineer",
            manager=previous_manager,
        )
    return UserChange(kind=kind, user=user, previous=previous)


def test_subject_and_bodies():
    diff = DiffResult(
        added=[_change(ChangeKind.ADDED, "new@example.com", manager="Boss")],
        removed=[_change(ChangeKind.REMOVED, "gone@example.com", manager="Old Mgr")],
        title_changed=[],
        manager_changed=[
            _change(
                ChangeKind.MANAGER_CHANGED,
                "move@example.com",
                manager="New Boss",
                previous_manager="Old Boss",
            )
        ],
    )
    assert (
        format_subject(diff)
        == "[GWS Directory] 1 added, 1 removed, 1 manager changed"
    )
    text = format_text_body(diff)
    assert "Added (1)" in text
    assert "manager: Boss" in text
    assert "Removed (1)" in text
    assert "manager: Old Mgr" in text
    assert "Manager changed (1)" in text
    assert "Old Boss -> New Boss" in text
    html = format_html_body(diff)
    assert "<h2>Manager changed (1)</h2>" in html
