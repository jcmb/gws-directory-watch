"""Directory fetch facade (People API or LDAP)."""

from __future__ import annotations

from gws_directory_watch.config import AppConfig
from gws_directory_watch.models import DirectoryUser


def fetch_users(cfg: AppConfig) -> dict[str, DirectoryUser]:
    if cfg.directory_backend == "people":
        from gws_directory_watch.people_directory import fetch_users_people

        return fetch_users_people(cfg)

    from gws_directory_watch.ldap_directory import fetch_users as fetch_users_ldap

    return fetch_users_ldap(cfg)
