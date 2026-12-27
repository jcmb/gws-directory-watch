"""Email digest formatting tests."""

from gws_directory_watch.models import ChangeKind, DiffResult, DirectoryUser, UserChange
from gws_directory_watch.report.email_digest import (
    format_html_body,
    format_subject,
    format_text_body,
)


def _change(kind: ChangeKind, email: str) -> UserChange:
    user = DirectoryUser(
        id="1",
        primary_email=email,
        full_name="Ada Lovelace",
        org_unit="/Engineering",
        suspended=False,
        title="Engineer",
    )
    return UserChange(kind=kind, user=user)


def test_subject_and_bodies():
    diff = DiffResult(
        added=[_change(ChangeKind.ADDED, "new@example.com")],
        removed=[_change(ChangeKind.REMOVED, "gone@example.com")],
        title_changed=[],
    )
    assert format_subject(diff) == "[GWS Directory] 1 added, 1 removed"
    text = format_text_body(diff)
    assert "Added (1)" in text
    assert "new@example.com" in text
    assert "Removed (1)" in text
    assert "gone@example.com" in text
    html = format_html_body(diff)
    assert "<h2>Added (1)</h2>" in html
    assert "new@example.com" in html
