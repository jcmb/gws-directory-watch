"""Reporter protocol."""

from __future__ import annotations

from typing import Protocol

from gws_directory_watch.models import DiffResult


class Reporter(Protocol):
    name: str

    def report(self, diff: DiffResult) -> None:
        """Publish a diff result."""
