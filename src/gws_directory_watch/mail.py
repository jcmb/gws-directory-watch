"""Send email via SMTP."""

from __future__ import annotations

import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from gws_directory_watch.config import SmtpConfig


def send_email(
    *,
    smtp: SmtpConfig,
    sender: str,
    recipients: list[str],
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    message = MIMEMultipart("alternative")
    message["To"] = ", ".join(recipients)
    message["From"] = sender
    message["Subject"] = subject
    message.attach(MIMEText(text_body, "plain", "utf-8"))
    message.attach(MIMEText(html_body, "html", "utf-8"))

    password = smtp.password
    if password is None or password == "":
        password = os.environ.get("SMTP_PASSWORD", "")

    try:
        if smtp.use_ssl:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(smtp.host, smtp.port, context=context, timeout=60) as server:
                if smtp.username:
                    server.login(smtp.username, password)
                server.sendmail(sender, recipients, message.as_string())
            return

        with smtplib.SMTP(smtp.host, smtp.port, timeout=60) as server:
            if smtp.use_tls:
                context = ssl.create_default_context()
                server.starttls(context=context)
            if smtp.username:
                server.login(smtp.username, password or "")
            server.sendmail(sender, recipients, message.as_string())
    except OSError as exc:
        raise RuntimeError(
            f"SMTP connection to {smtp.host}:{smtp.port} failed: {exc}"
        ) from exc
