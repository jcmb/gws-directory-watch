"""Compare directory snapshots."""

from __future__ import annotations

from collections.abc import Mapping

from gws_directory_watch.config import DetectConfig
from gws_directory_watch.models import ChangeKind, DiffResult, DirectoryUser, UserChange


def diff_users(
    previous: Mapping[str, DirectoryUser],
    current: Mapping[str, DirectoryUser],
    detect: DetectConfig,
) -> DiffResult:
    """Diff by stable user id."""
    added: list[UserChange] = []
    removed: list[UserChange] = []
    title_changed: list[UserChange] = []
    manager_changed: list[UserChange] = []

    if detect.adds:
        for user_id, user in current.items():
            if user_id not in previous:
                added.append(UserChange(kind=ChangeKind.ADDED, user=user))

    if detect.removes:
        for user_id, user in previous.items():
            if user_id not in current:
                removed.append(UserChange(kind=ChangeKind.REMOVED, user=user))

    if detect.title_changes:
        for user_id, user in current.items():
            old = previous.get(user_id)
            if old is None:
                continue
            if (old.title or "") != (user.title or ""):
                title_changed.append(
                    UserChange(
                        kind=ChangeKind.TITLE_CHANGED,
                        user=user,
                        previous=old,
                    )
                )

    if detect.manager_changes:
        for user_id, user in current.items():
            old = previous.get(user_id)
            if old is None:
                continue
            if (old.manager or "") != (user.manager or ""):
                manager_changed.append(
                    UserChange(
                        kind=ChangeKind.MANAGER_CHANGED,
                        user=user,
                        previous=old,
                    )
                )

    added.sort(key=lambda c: c.user.primary_email.lower())
    removed.sort(key=lambda c: c.user.primary_email.lower())
    title_changed.sort(key=lambda c: c.user.primary_email.lower())
    manager_changed.sort(key=lambda c: c.user.primary_email.lower())
    return DiffResult(
        added=added,
        removed=removed,
        title_changed=title_changed,
        manager_changed=manager_changed,
    )
