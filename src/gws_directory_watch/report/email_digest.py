"""Email digest reporter."""

from __future__ import annotations

from html import escape

from gws_directory_watch.config import SmtpConfig
from gws_directory_watch.mail import send_email
from gws_directory_watch.models import ChangeKind, DiffResult, UserChange


def format_subject(diff: DiffResult) -> str:
    parts: list[str] = []
    if diff.added:
        parts.append(f"{len(diff.added)} added")
    if diff.removed:
        parts.append(f"{len(diff.removed)} removed")
    if diff.title_changed:
        parts.append(f"{len(diff.title_changed)} title changed")
    if diff.manager_changed:
        parts.append(f"{len(diff.manager_changed)} manager changed")
    if not parts:
        return "[GWS Directory] no changes"
    return "[GWS Directory] " + ", ".join(parts)


def _format_user_line(change: UserChange) -> str:
    user = change.user
    bits = [user.primary_email]
    if user.full_name:
        bits.append(user.full_name)
    if user.org_unit:
        bits.append(user.org_unit)
    if user.title:
        bits.append(user.title)
    if user.suspended:
        bits.append("suspended")

    if change.kind == ChangeKind.REMOVED:
        manager = user.manager or "(unknown)"
        bits.append(f"manager: {manager}")
    elif change.kind == ChangeKind.ADDED and user.manager:
        bits.append(f"manager: {user.manager}")
    elif change.kind == ChangeKind.MANAGER_CHANGED and change.previous is not None:
        bits.append(
            f"manager: {change.previous.manager or '(none)'} -> {user.manager or '(none)'}"
        )
    elif change.kind == ChangeKind.TITLE_CHANGED and change.previous is not None:
        bits.append(f"title: {change.previous.title!r} -> {user.title!r}")
        if user.manager:
            bits.append(f"manager: {user.manager}")
    elif user.manager:
        bits.append(f"manager: {user.manager}")

    return " | ".join(bits)


def format_text_body(diff: DiffResult) -> str:
    lines: list[str] = ["Google Workspace directory changes", ""]
    if not diff.has_changes:
        lines.append("No changes detected.")
        return "\n".join(lines)

    if diff.added:
        lines.append(f"Added ({len(diff.added)})")
        lines.extend(f"  + {_format_user_line(c)}" for c in diff.added)
        lines.append("")
    if diff.removed:
        lines.append(f"Removed ({len(diff.removed)})")
        lines.extend(f"  - {_format_user_line(c)}" for c in diff.removed)
        lines.append("")
    if diff.title_changed:
        lines.append(f"Title changed ({len(diff.title_changed)})")
        lines.extend(f"  ~ {_format_user_line(c)}" for c in diff.title_changed)
        lines.append("")
    if diff.manager_changed:
        lines.append(f"Manager changed ({len(diff.manager_changed)})")
        lines.extend(f"  ~ {_format_user_line(c)}" for c in diff.manager_changed)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _html_section(title: str, changes: list[UserChange], marker: str) -> str:
    items = "".join(
        f"<li><code>{escape(marker)}</code> {escape(_format_user_line(c))}</li>"
        for c in changes
    )
    return f"<h2>{escape(title)} ({len(changes)})</h2><ul>{items}</ul>"


def format_html_body(diff: DiffResult) -> str:
    parts = ["<html><body>", "<h1>Google Workspace directory changes</h1>"]
    if not diff.has_changes:
        parts.append("<p>No changes detected.</p>")
    else:
        if diff.added:
            parts.append(_html_section("Added", diff.added, "+"))
        if diff.removed:
            parts.append(_html_section("Removed", diff.removed, "-"))
        if diff.title_changed:
            parts.append(_html_section("Title changed", diff.title_changed, "~"))
        if diff.manager_changed:
            parts.append(_html_section("Manager changed", diff.manager_changed, "~"))
    parts.append("</body></html>")
    return "".join(parts)


class EmailDigestReporter:
    name = "email"

    def __init__(
        self,
        *,
        smtp: SmtpConfig,
        sender: str,
        recipients: list[str],
        only_on_changes: bool = True,
        dry_run: bool = False,
    ) -> None:
        self.smtp = smtp
        self.sender = sender
        self.recipients = recipients
        self.only_on_changes = only_on_changes
        self.dry_run = dry_run

    def report(self, diff: DiffResult) -> None:
        if self.only_on_changes and not diff.has_changes:
            return

        subject = format_subject(diff)
        text_body = format_text_body(diff)
        html_body = format_html_body(diff)

        if self.dry_run:
            print(
                f"[dry-run] would SMTP {self.smtp.host}:{self.smtp.port} "
                f"email {self.recipients} from {self.sender}: {subject}"
            )
            print(text_body)
            return

        send_email(
            smtp=self.smtp,
            sender=self.sender,
            recipients=self.recipients,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
