"""Shared data models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ChangeKind(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    TITLE_CHANGED = "title_changed"
    MANAGER_CHANGED = "manager_changed"


@dataclass(frozen=True, slots=True)
class DirectoryUser:
    id: str
    primary_email: str
    full_name: str
    org_unit: str
    suspended: bool
    title: str
    manager: str = ""


@dataclass(frozen=True, slots=True)
class UserChange:
    kind: ChangeKind
    user: DirectoryUser
    previous: DirectoryUser | None = None


@dataclass(frozen=True, slots=True)
class DiffResult:
    added: list[UserChange]
    removed: list[UserChange]
    title_changed: list[UserChange]
    manager_changed: list[UserChange]

    @property
    def has_changes(self) -> bool:
        return bool(
            self.added or self.removed or self.title_changed or self.manager_changed
        )

    @property
    def total(self) -> int:
        return (
            len(self.added)
            + len(self.removed)
            + len(self.title_changed)
            + len(self.manager_changed)
        )
