"""Config loading tests."""

from pathlib import Path

import pytest

from gws_directory_watch.config import load_config

PEOPLE_MIN = """
directory_backend: people
people:
  client_secrets_file: ./secrets/client_secret.json
  token_file: ./secrets/token.json
mail_from: noreply@example.com
smtp:
  host: smtp.example.com
recipients:
  - you@example.com
"""


def test_load_people_config(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text(PEOPLE_MIN, encoding="utf-8")
    cfg = load_config(path)
    assert cfg.directory_backend == "people"
    assert cfg.people is not None
    assert cfg.people.client_secrets_file == Path("./secrets/client_secret.json")
    assert "DIRECTORY_SOURCE_TYPE_DOMAIN_PROFILE" in cfg.people.sources


def test_load_ldap_config(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text(
        """
directory_backend: ldap
ldap:
  host: ldap.example.com
  port: 636
  use_ssl: true
  bind_dn: "uid=reader,dc=example,dc=com"
  base_dn: "ou=people,dc=example,dc=com"
mail_from: noreply@example.com
smtp:
  host: smtp.example.com
recipients:
  - you@example.com
""",
        encoding="utf-8",
    )
    cfg = load_config(path)
    assert cfg.directory_backend == "ldap"
    assert cfg.ldap is not None
    assert cfg.ldap.host == "ldap.example.com"


def test_email_requires_smtp(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text(
        """
directory_backend: people
people:
  client_secrets_file: ./secrets/client_secret.json
mail_from: noreply@example.com
recipients:
  - you@example.com
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="smtp"):
        load_config(path)
