"""LDAP directory client."""

from __future__ import annotations

import os
import ssl
from pathlib import Path
from typing import Any

from ldap3 import ALL, SUBTREE, Connection, Server, Tls
from ldap3.core.exceptions import LDAPException

from gws_directory_watch.config import AppConfig, LdapAttributes, LdapConfig
from gws_directory_watch.models import DirectoryUser


def _attr_first(entry_attrs: dict[str, Any], name: str) -> str:
    if not name:
        return ""
    values = entry_attrs.get(name)
    if values is None:
        return ""
    if isinstance(values, (list, tuple)):
        if not values:
            return ""
        return str(values[0]).strip()
    return str(values).strip()


def _truthy(value: str) -> bool:
    return value.lower() in {"1", "true", "yes", "y", "suspended", "disabled"}


def _resolve_optional_path(cfg: AppConfig, path: Path | None) -> Path | None:
    if path is None:
        return None
    return cfg.resolve_path(path)


def _build_tls(cfg: AppConfig, ldap: LdapConfig) -> Tls | None:
    if not (ldap.use_ssl or ldap.start_tls or ldap.client_cert_file or ldap.ca_certs_file):
        return None

    validate = ssl.CERT_REQUIRED if ldap.validate_certs else ssl.CERT_NONE
    ca = _resolve_optional_path(cfg, ldap.ca_certs_file)
    cert = _resolve_optional_path(cfg, ldap.client_cert_file)
    key = _resolve_optional_path(cfg, ldap.client_key_file)

    return Tls(
        local_private_key_file=str(key) if key else None,
        local_certificate_file=str(cert) if cert else None,
        ca_certs_file=str(ca) if ca else None,
        validate=validate,
        version=ssl.PROTOCOL_TLS_CLIENT,
    )


def _bind_password(ldap: LdapConfig) -> str | None:
    if ldap.bind_password:
        return ldap.bind_password
    env = os.environ.get("LDAP_BIND_PASSWORD")
    return env if env else None


def connect_ldap(cfg: AppConfig) -> Connection:
    if cfg.ldap is None:
        raise RuntimeError("LDAP config is missing")
    ldap = cfg.ldap
    tls = _build_tls(cfg, ldap)
    server = Server(
        ldap.host,
        port=ldap.port,
        use_ssl=ldap.use_ssl,
        tls=tls,
        get_info=ALL,
    )
    password = _bind_password(ldap)
    conn = Connection(
        server,
        user=ldap.bind_dn,
        password=password,
        auto_bind=False,
        raise_exceptions=True,
    )
    if ldap.start_tls and not ldap.use_ssl:
        conn.open()
        conn.start_tls()
    if not conn.bind():
        raise RuntimeError(f"LDAP bind failed: {conn.result}")
    return conn


def _entry_to_user(
    *,
    dn: str,
    attrs: dict[str, Any],
    mapping: LdapAttributes,
) -> DirectoryUser | None:
    email = _attr_first(attrs, mapping.email)
    if not email:
        return None

    user_id = _attr_first(attrs, mapping.id) or dn
    full_name = _attr_first(attrs, mapping.full_name)
    org_unit = _attr_first(attrs, mapping.org_unit)
    title = _attr_first(attrs, mapping.title)
    manager = _attr_first(attrs, mapping.manager) if mapping.manager else ""
    suspended = False
    if mapping.suspended:
        suspended = _truthy(_attr_first(attrs, mapping.suspended))

    return DirectoryUser(
        id=user_id,
        primary_email=email,
        full_name=full_name,
        org_unit=org_unit,
        suspended=suspended,
        title=title,
        manager=manager,
    )


def _attributes_to_request(mapping: LdapAttributes) -> list[str]:
    names = [mapping.id, mapping.email, mapping.full_name, mapping.org_unit, mapping.title]
    if mapping.manager:
        names.append(mapping.manager)
    if mapping.suspended:
        names.append(mapping.suspended)
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def fetch_users(cfg: AppConfig) -> dict[str, DirectoryUser]:
    if cfg.ldap is None:
        raise RuntimeError("LDAP config is missing")
    ldap = cfg.ldap
    users: dict[str, DirectoryUser] = {}
    attrs = _attributes_to_request(ldap.attributes)

    try:
        with connect_ldap(cfg) as conn:
            entries = conn.extend.standard.paged_search(
                search_base=ldap.base_dn,
                search_filter=ldap.search_filter,
                search_scope=SUBTREE,
                attributes=attrs,
                paged_size=ldap.page_size,
                generator=True,
            )
            for entry in entries:
                if entry.get("type") != "searchResEntry":
                    continue
                user = _entry_to_user(
                    dn=str(entry.get("dn") or ""),
                    attrs=entry.get("attributes") or {},
                    mapping=ldap.attributes,
                )
                if user is not None:
                    users[user.id] = user
    except LDAPException as exc:
        raise RuntimeError(f"LDAP search failed: {exc}") from exc

    return users


def check_ldap(cfg: AppConfig) -> tuple[bool, str]:
    """Bind and run a tiny search to verify connectivity."""
    if cfg.ldap is None:
        return False, "LDAP check failed: directory_backend is not ldap / ldap config missing"
    ldap = cfg.ldap
    try:
        with connect_ldap(cfg) as conn:
            conn.search(
                search_base=ldap.base_dn,
                search_filter=ldap.search_filter,
                search_scope=SUBTREE,
                attributes=[ldap.attributes.email],
                size_limit=1,
            )
            # result 0 = success, 4 = sizeLimitExceeded (still proves connectivity)
            code = conn.result.get("result")
            if code not in (0, 4):
                return False, f"LDAP search failed: {conn.result}"
            return True, (
                f"LDAP OK: bound to {ldap.host}:{ldap.port}, "
                f"base={ldap.base_dn}, sample_entries={len(conn.entries)}"
            )
    except Exception as exc:  # noqa: BLE001
        return False, f"LDAP check failed: {exc}"
