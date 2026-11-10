import pytest

from app.identity.roles import MAX_RECOMMENDED_ADMINS, admin_limit_warning


@pytest.mark.parametrize("admins", [0, 1, 2])
def test_no_warning_up_to_recommended_limit(admins):
    assert admin_limit_warning(admins) is None


def test_warning_above_limit_names_the_numbers():
    warning = admin_limit_warning(3)
    assert warning is not None
    assert "3" in warning and str(MAX_RECOMMENDED_ADMINS) in warning


def test_recommended_limit_is_two():
    assert MAX_RECOMMENDED_ADMINS == 2
