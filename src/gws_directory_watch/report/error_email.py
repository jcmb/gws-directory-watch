"""Email notification when a directory run fails."""

from __future__ import annotations

import traceback
from html import escape

from gws_directory_watch.config import AppConfig
from gws_directory_watch.mail import send_email


def format_error_subject(error: BaseException | str) -> str:
    text = str(error).strip() or error.__class__.__name__
    # Keep subject short for mail clients.
    summary = text.splitlines()[0][:120]
    return f"[GWS Directory] ERROR: {summary}"


def format_error_text(
    *,
    error: BaseException | str,
    config_path: str,
    backend: str,
    tb: str | None = None,
) -> str:
    lines = [
        "gws-directory-watch run failed.",
        "",
        f"Config: {config_path}",
        f"Backend: {backend}",
        f"Error: {error}",
        "",
    ]
    if tb:
        lines.extend(["Traceback:", tb.rstrip(), ""])
    lines.append(
        "Common causes: missing/expired OAuth token (run login again), "
        "missing client_secret.json, People API disabled, or network/SMTP issues."
    )
    return "\n".join(lines) + "\n"


def format_error_html(
    *,
    error: BaseException | str,
    config_path: str,
    backend: str,
    tb: str | None = None,
) -> str:
    parts = [
        "<html><body>",
        "<h1>gws-directory-watch run failed</h1>",
        f"<p><b>Config:</b> {escape(config_path)}<br/>",
        f"<b>Backend:</b> {escape(backend)}<br/>",
        f"<b>Error:</b> {escape(str(error))}</p>",
    ]
    if tb:
        parts.append(f"<pre>{escape(tb.rstrip())}</pre>")
    parts.append(
        "<p>Common causes: missing/expired OAuth token "
        "(<code>gws-directory-watch login</code>), missing "
        "<code>client_secret.json</code>, People API disabled, or network/SMTP issues.</p>"
    )
    parts.append("</body></html>")
    return "".join(parts)


def notify_run_error(
    cfg: AppConfig,
    error: BaseException | str,
    *,
    dry_run: bool = False,
    include_traceback: bool = True,
) -> bool:
    """Send an error alert email. Returns True if sent (or dry-run printed)."""
    if not cfg.reporters.email.on_error:
        return False
    if cfg.smtp is None or not cfg.mail_from:
        print(
            "warning: cannot send error email (smtp/mail_from not configured)",
            flush=True,
        )
        return False

    tb: str | None = None
    if include_traceback and isinstance(error, BaseException):
        tb = "".join(traceback.format_exception(type(error), error, error.__traceback__))

    subject = format_error_subject(error)
    text_body = format_error_text(
        error=error,
        config_path=str(cfg.config_path),
        backend=cfg.directory_backend,
        tb=tb,
    )
    html_body = format_error_html(
        error=error,
        config_path=str(cfg.config_path),
        backend=cfg.directory_backend,
        tb=tb,
    )

    if dry_run:
        print(f"[dry-run] would email error alert to {cfg.recipients}: {subject}")
        print(text_body)
        return True

    send_email(
        smtp=cfg.smtp,
        sender=cfg.mail_from,
        recipients=cfg.recipients,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
    print(f"Error alert emailed to {', '.join(cfg.recipients)}")
    return True
