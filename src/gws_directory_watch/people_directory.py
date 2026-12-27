"""Google People API domain directory client."""

from __future__ import annotations

from typing import Any

from googleapiclient.discovery import build

from gws_directory_watch.auth import OAUTH_SCOPES, get_oauth_credentials
from gws_directory_watch.config import AppConfig
from gws_directory_watch.models import DirectoryUser

READ_MASK = "metadata,names,emailAddresses,organizations,relations"


def _primary_or_first(items: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    if not items:
        return None
    for item in items:
        if item.get("metadata", {}).get("primary"):
            return item
    return items[0]


def _manager_from_relations(relations: list[dict[str, Any]] | None) -> str:
    """Extract manager display name/email from People relations (org-chart link)."""
    if not relations:
        return ""
    for rel in relations:
        rel_type = str(rel.get("type") or "").strip().lower()
        formatted = str(rel.get("formattedType") or "").strip().lower()
        if rel_type == "manager" or formatted == "manager":
            return str(rel.get("person") or "").strip()
    return ""


def _person_to_user(person: dict[str, Any]) -> DirectoryUser | None:
    metadata = person.get("metadata") or {}
    if metadata.get("deleted"):
        return None

    resource_name = str(person.get("resourceName") or "").strip()
    if not resource_name:
        return None

    email_item = _primary_or_first(person.get("emailAddresses"))
    email = str((email_item or {}).get("value") or "").strip()
    if not email:
        return None

    name_item = _primary_or_first(person.get("names"))
    full_name = str((name_item or {}).get("displayName") or "").strip()

    org_item = _primary_or_first(person.get("organizations"))
    title = str((org_item or {}).get("title") or "").strip()
    org_unit = str(
        (org_item or {}).get("department")
        or (org_item or {}).get("name")
        or ""
    ).strip()
    manager = _manager_from_relations(person.get("relations"))

    return DirectoryUser(
        id=resource_name,
        primary_email=email,
        full_name=full_name,
        org_unit=org_unit,
        suspended=False,
        title=title,
        manager=manager,
    )


def fetch_users_people(cfg: AppConfig) -> dict[str, DirectoryUser]:
    assert cfg.people is not None
    people_cfg = cfg.people
    credentials = get_oauth_credentials(
        client_secrets_file=cfg.resolve_path(people_cfg.client_secrets_file),
        token_file=cfg.resolve_path(people_cfg.token_file),
        scopes=OAUTH_SCOPES,
        interactive=False,
    )
    service = build("people", "v1", credentials=credentials, cache_discovery=False)

    users: dict[str, DirectoryUser] = {}
    page_token: str | None = None
    while True:
        request = (
            service.people()
            .listDirectoryPeople(
                readMask=READ_MASK,
                sources=people_cfg.sources,
                pageSize=people_cfg.page_size,
                pageToken=page_token,
            )
        )
        response = request.execute()
        for person in response.get("people") or []:
            user = _person_to_user(person)
            if user is not None:
                users[user.id] = user
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return users
