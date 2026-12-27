"""LDAP entry mapping tests."""

from gws_directory_watch.config import LdapAttributes
from gws_directory_watch.ldap_directory import _entry_to_user


def test_entry_to_user_maps_attributes():
    user = _entry_to_user(
        dn="uid=ada,ou=people,dc=example,dc=com",
        attrs={
            "entryUUID": ["abc-123"],
            "mail": ["ada@example.com"],
            "cn": ["Ada Lovelace"],
            "ou": ["Engineering"],
            "title": ["Engineer"],
        },
        mapping=LdapAttributes(),
    )
    assert user is not None
    assert user.id == "abc-123"
    assert user.primary_email == "ada@example.com"
    assert user.full_name == "Ada Lovelace"
    assert user.org_unit == "Engineering"
    assert user.title == "Engineer"


def test_entry_without_email_skipped():
    user = _entry_to_user(
        dn="uid=x,dc=example,dc=com",
        attrs={"cn": ["No Mail"]},
        mapping=LdapAttributes(),
    )
    assert user is None


def test_falls_back_to_dn_for_id():
    user = _entry_to_user(
        dn="uid=ada,dc=example,dc=com",
        attrs={"mail": ["ada@example.com"]},
        mapping=LdapAttributes(),
    )
    assert user is not None
    assert user.id == "uid=ada,dc=example,dc=com"
