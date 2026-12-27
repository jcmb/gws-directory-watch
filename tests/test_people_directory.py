"""People API person mapping tests."""

from gws_directory_watch.people_directory import _person_to_user


def test_person_to_user_maps_fields():
    user = _person_to_user(
        {
            "resourceName": "people/abc",
            "names": [{"displayName": "Ada Lovelace", "metadata": {"primary": True}}],
            "emailAddresses": [{"value": "ada@example.com", "metadata": {"primary": True}}],
            "organizations": [
                {
                    "title": "Engineer",
                    "department": "Engineering",
                    "metadata": {"primary": True},
                }
            ],
            "relations": [{"type": "manager", "person": "Charles Babbage"}],
        }
    )
    assert user is not None
    assert user.id == "people/abc"
    assert user.primary_email == "ada@example.com"
    assert user.full_name == "Ada Lovelace"
    assert user.title == "Engineer"
    assert user.org_unit == "Engineering"
    assert user.manager == "Charles Babbage"


def test_person_without_email_skipped():
    assert _person_to_user({"resourceName": "people/x", "names": [{"displayName": "X"}]}) is None
