"""Google Chat incoming webhook reporter (phase 2 stub)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from gws_directory_watch.models import DiffResult
from gws_directory_watch.report.email_digest import format_subject, format_text_body


class ChatWebhookReporter:
    """POST a plain-text summary to a Google Chat incoming webhook.

    Disabled by default. Enable with reporters.chat.enabled and webhook_url.
    """

    name = "chat"

    def __init__(
        self,
        *,
        webhook_url: str,
        only_on_changes: bool = True,
        dry_run: bool = False,
    ) -> None:
        self.webhook_url = webhook_url.strip()
        self.only_on_changes = only_on_changes
        self.dry_run = dry_run

    def report(self, diff: DiffResult) -> None:
        if self.only_on_changes and not diff.has_changes:
            return
        if not self.webhook_url:
            raise ValueError("Chat webhook enabled but reporters.chat.webhook_url is empty")

        text = f"{format_subject(diff)}\n\n{format_text_body(diff)}"
        payload = json.dumps({"text": text}).encode("utf-8")

        if self.dry_run:
            print(f"[dry-run] would POST Chat webhook ({len(payload)} bytes)")
            print(text)
            return

        request = urllib.request.Request(
            self.webhook_url,
            data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                if response.status >= 400:
                    raise RuntimeError(f"Chat webhook HTTP {response.status}")
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Chat webhook HTTP {exc.code}: {exc.reason}") from exc
