from datetime import date, datetime, timezone

from app.models import AssetType
from app.services.audit import MASK, diff, to_jsonable


def test_to_jsonable_uses_enum_value_not_name():
    assert to_jsonable(AssetType.HARDWARE) == "hardware"


def test_to_jsonable_dates():
    assert to_jsonable(date(2026, 11, 5)) == "2026-11-05"
    assert to_jsonable(datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)) == "2026-11-05T12:00:00+00:00"


def test_to_jsonable_passes_plain_values():
    assert to_jsonable(3) == 3
    assert to_jsonable(None) is None


def test_diff_returns_only_changed_fields():
    before = {"name": "CRM", "integrity": 2, "location": None}
    after = {"name": "CRM", "integrity": 3, "location": None}
    assert diff(before, after) == {"integrity": {"old": 2, "new": 3}}


def test_diff_without_changes_is_empty():
    assert diff({"a": 1}, {"a": 1}) == {}


def test_diff_on_create_skips_empty_fields():
    assert diff({}, {"name": "CRM", "location": None}) == {"name": {"old": None, "new": "CRM"}}


def test_diff_masks_sensitive_fields():
    changes = diff({"hashed_password": "hash-a"}, {"hashed_password": "hash-b"})
    assert changes == {"hashed_password": {"old": MASK, "new": MASK}}


def test_diff_masks_sensitive_field_on_create():
    assert diff({}, {"hashed_password": "hash"}) == {"hashed_password": {"old": None, "new": MASK}}
