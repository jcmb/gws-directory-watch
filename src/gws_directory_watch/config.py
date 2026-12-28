"""Load and validate YAML configuration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

DirectoryBackend = Literal["people", "ldap"]


@dataclass(frozen=True, slots=True)
class DetectConfig:
    adds: bool = True
    removes: bool = True
    title_changes: bool = True
    manager_changes: bool = True


@dataclass(frozen=True, slots=True)
class EmailReporterConfig:
    enabled: bool = True
    only_on_changes: bool = True
    on_error: bool = True


@dataclass(frozen=True, slots=True)
class ChatReporterConfig:
    enabled: bool = False
    webhook_url: str = ""


@dataclass(frozen=True, slots=True)
class ReportersConfig:
    email: EmailReporterConfig
    chat: ChatReporterConfig


@dataclass(frozen=True, slots=True)
class SmtpConfig:
    host: str
    port: int = 25
    use_tls: bool = False
    use_ssl: bool = False
    username: str | None = None
    password: str | None = None


@dataclass(frozen=True, slots=True)
class PeopleConfig:
    client_secrets_file: Path
    token_file: Path
    sources: list[str]
    page_size: int = 1000


@dataclass(frozen=True, slots=True)
class LdapAttributes:
    """LDAP attribute names mapped into DirectoryUser fields."""

    id: str = "entryUUID"
    email: str = "mail"
    full_name: str = "cn"
    org_unit: str = "ou"
    title: str = "title"
    manager: str | None = "manager"
    suspended: str | None = None


@dataclass(frozen=True, slots=True)
class LdapConfig:
    host: str
    port: int
    use_ssl: bool
    start_tls: bool
    bind_dn: str | None
    bind_password: str | None
    base_dn: str
    search_filter: str
    page_size: int
    attributes: LdapAttributes
    ca_certs_file: Path | None
    client_cert_file: Path | None
    client_key_file: Path | None
    validate_certs: bool


@dataclass(frozen=True, slots=True)
class AppConfig:
    directory_backend: DirectoryBackend
    people: PeopleConfig | None
    ldap: LdapConfig | None
    mail_from: str | None
    smtp: SmtpConfig | None
    recipients: list[str]
    detect: DetectConfig
    reporters: ReportersConfig
    sqlite_path: Path
    config_path: Path

    def resolve_path(self, path: Path) -> Path:
        if path.is_absolute():
            return path
        return (self.config_path.parent / path).resolve()


def _require_str(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"config.{key} must be a non-empty string")
    return value.strip()


def _optional_str(data: dict[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"config.{key} must be a non-empty string when set")
    return value.strip()


def _optional_path(data: dict[str, Any], key: str) -> Path | None:
    value = _optional_str(data, key)
    return Path(value) if value else None


DEFAULT_SMTP_HOST = "smtp.trimble.com"


def _load_smtp(raw: dict[str, Any] | None) -> SmtpConfig | None:
    if not raw:
        return None
    host = str(raw.get("host") or DEFAULT_SMTP_HOST).strip()
    if not host:
        raise ValueError("config.smtp.host must be a non-empty string")
    if host.upper().startswith("REPLACE_WITH"):
        raise ValueError(
            "config.smtp.host is still a placeholder; set a real SMTP hostname "
            f"(default: {DEFAULT_SMTP_HOST}) or set reporters.email.enabled: false"
        )
    port = int(raw.get("port") or 25)
    username = raw.get("username")
    password = raw.get("password")
    return SmtpConfig(
        host=host,
        port=port,
        use_tls=bool(raw.get("use_tls", False)),
        use_ssl=bool(raw.get("use_ssl", False)),
        username=str(username).strip() if username else None,
        password=str(password) if password not in (None, "") else None,
    )


def _load_people(raw: dict[str, Any] | None) -> PeopleConfig:
    raw = raw or {}
    client_secrets = _optional_path(raw, "client_secrets_file") or Path(
        "./secrets/client_secret.json"
    )
    token_file = _optional_path(raw, "token_file") or Path("./secrets/token.json")
    sources_raw = raw.get("sources") or [
        "DIRECTORY_SOURCE_TYPE_DOMAIN_PROFILE",
        "DIRECTORY_SOURCE_TYPE_DOMAIN_CONTACT",
    ]
    if not isinstance(sources_raw, list) or not sources_raw:
        raise ValueError("config.people.sources must be a non-empty list")
    sources = [str(s).strip() for s in sources_raw if str(s).strip()]
    return PeopleConfig(
        client_secrets_file=client_secrets,
        token_file=token_file,
        sources=sources,
        page_size=int(raw.get("page_size") or 1000),
    )


def _load_ldap_attributes(raw: dict[str, Any] | None) -> LdapAttributes:
    raw = raw or {}
    suspended = raw.get("suspended")
    manager = raw.get("manager", "manager")
    return LdapAttributes(
        id=str(raw.get("id") or "entryUUID"),
        email=str(raw.get("email") or "mail"),
        full_name=str(raw.get("full_name") or "cn"),
        org_unit=str(raw.get("org_unit") or "ou"),
        title=str(raw.get("title") or "title"),
        manager=str(manager).strip() if manager else None,
        suspended=str(suspended).strip() if suspended else None,
    )


def _load_ldap(raw: dict[str, Any] | None) -> LdapConfig:
    if not raw or not isinstance(raw, dict):
        raise ValueError("config.ldap is required when directory_backend is ldap")
    host = str(raw.get("host") or "").strip()
    if not host:
        raise ValueError("config.ldap.host must be a non-empty string")
    base_dn = str(raw.get("base_dn") or "").strip()
    if not base_dn:
        raise ValueError("config.ldap.base_dn must be a non-empty string")

    use_ssl = bool(raw.get("use_ssl", True))
    start_tls = bool(raw.get("start_tls", False))
    default_port = 636 if use_ssl else 389

    return LdapConfig(
        host=host,
        port=int(raw.get("port") or default_port),
        use_ssl=use_ssl,
        start_tls=start_tls,
        bind_dn=_optional_str(raw, "bind_dn"),
        bind_password=_optional_str(raw, "bind_password"),
        base_dn=base_dn,
        search_filter=str(
            raw.get("search_filter") or "(&(objectClass=inetOrgPerson)(mail=*))"
        ),
        page_size=int(raw.get("page_size") or 500),
        attributes=_load_ldap_attributes(
            raw.get("attributes") if isinstance(raw.get("attributes"), dict) else None
        ),
        ca_certs_file=_optional_path(raw, "ca_certs_file"),
        client_cert_file=_optional_path(raw, "client_cert_file"),
        client_key_file=_optional_path(raw, "client_key_file"),
        validate_certs=bool(raw.get("validate_certs", True)),
    )


def load_config(path: Path | str) -> AppConfig:
    config_path = Path(path).expanduser().resolve()
    if not config_path.is_file():
        raise FileNotFoundError(f"Config not found: {config_path}")

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Config root must be a mapping")

    backend_raw = str(raw.get("directory_backend") or "people").strip().lower()
    if backend_raw not in ("people", "ldap"):
        raise ValueError("config.directory_backend must be 'people' or 'ldap'")
    directory_backend: DirectoryBackend = backend_raw  # type: ignore[assignment]

    detect_raw = raw.get("detect") or {}
    reporters_raw = raw.get("reporters") or {}
    email_raw = reporters_raw.get("email") or {}
    chat_raw = reporters_raw.get("chat") or {}

    recipients = raw.get("recipients") or []
    if not isinstance(recipients, list) or not recipients:
        raise ValueError("config.recipients must be a non-empty list")
    if not all(isinstance(r, str) and r.strip() for r in recipients):
        raise ValueError("config.recipients entries must be non-empty strings")

    detect = DetectConfig(
        adds=bool(detect_raw.get("adds", True)),
        removes=bool(detect_raw.get("removes", True)),
        title_changes=bool(detect_raw.get("title_changes", True)),
        manager_changes=bool(detect_raw.get("manager_changes", True)),
    )
    email_enabled = bool(email_raw.get("enabled", True))
    email_on_error = bool(email_raw.get("on_error", True))
    reporters = ReportersConfig(
        email=EmailReporterConfig(
            enabled=email_enabled,
            only_on_changes=bool(email_raw.get("only_on_changes", True)),
            on_error=email_on_error,
        ),
        chat=ChatReporterConfig(
            enabled=bool(chat_raw.get("enabled", False)),
            webhook_url=str(chat_raw.get("webhook_url") or "").strip(),
        ),
    )

    mail_from = _optional_str(raw, "mail_from")
    smtp = _load_smtp(raw.get("smtp") if isinstance(raw.get("smtp"), dict) else None)
    sqlite_path = Path(str(raw.get("sqlite_path") or "./data/snapshot.db"))

    people: PeopleConfig | None = None
    ldap: LdapConfig | None = None
    if directory_backend == "people":
        people_raw = raw.get("people") if isinstance(raw.get("people"), dict) else {}
        # Also accept top-level client_secrets_file / token_file for convenience.
        merged = dict(people_raw or {})
        if "client_secrets_file" not in merged and raw.get("client_secrets_file"):
            merged["client_secrets_file"] = raw.get("client_secrets_file")
        if "token_file" not in merged and raw.get("token_file"):
            merged["token_file"] = raw.get("token_file")
        people = _load_people(merged)
    else:
        ldap = _load_ldap(raw.get("ldap") if isinstance(raw.get("ldap"), dict) else None)

    if email_enabled or email_on_error:
        if not mail_from:
            raise ValueError(
                "config.mail_from is required when email reporting or on_error is enabled"
            )
        if smtp is None:
            raise ValueError(
                "config.smtp is required when email reporting or on_error is enabled"
            )

    return AppConfig(
        directory_backend=directory_backend,
        people=people,
        ldap=ldap,
        mail_from=mail_from,
        smtp=smtp,
        recipients=[r.strip() for r in recipients],
        detect=detect,
        reporters=reporters,
        sqlite_path=sqlite_path,
        config_path=config_path,
    )
