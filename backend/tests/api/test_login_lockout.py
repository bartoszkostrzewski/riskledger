"""Czasowa blokada konta po serii nieudanych logowań."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.identity import service
from app.models import Role, User
from tests.conftest import TEST_PASSWORD, headers_for

WRONG = "zupelnie-zle-haslo"


def _login(client, email, password=TEST_PASSWORD):
    return client.post("/api/v1/auth/login", data={"username": email, "password": password})


def _fail(client, email, times):
    for _ in range(times):
        assert _login(client, email, WRONG).status_code == 401


@pytest.fixture
def three_attempts(monkeypatch):
    """Krótszy limit, żeby testy nie liczyły dziesięciu skrótów Argon2 za każdym razem."""
    monkeypatch.setattr(settings, "login_max_failed_attempts", 3)


def test_ten_failures_lock_the_account_even_for_correct_password(client, db, make_user):
    user = make_user(Role.EMPLOYEE)
    _fail(client, user.email, 10)
    assert _login(client, user.email).status_code == 401
    db.refresh(user)
    assert user.locked_until is not None


def test_nine_failures_do_not_lock(client, db, make_user):
    user = make_user(Role.EMPLOYEE)
    _fail(client, user.email, 9)
    assert _login(client, user.email).status_code == 200


def test_success_resets_the_counter(client, db, make_user, three_attempts):
    user = make_user(Role.EMPLOYEE)
    _fail(client, user.email, 2)
    assert _login(client, user.email).status_code == 200
    _fail(client, user.email, 2)
    # 2 + 2 po udanym logowaniu to nie 4 z rzędu: konto nadal działa.
    assert _login(client, user.email).status_code == 200


def test_lock_expires_after_configured_time(db, make_user, three_attempts):
    # Czas podajemy wprost (now=...), zamiast czekać 15 minut.
    user = make_user(Role.EMPLOYEE)
    start = datetime.now(timezone.utc)
    for _ in range(3):
        assert service.authenticate(db, user.email, WRONG, now=start) is None
    assert service.authenticate(db, user.email, TEST_PASSWORD, now=start + timedelta(minutes=14)) is None
    assert service.authenticate(db, user.email, TEST_PASSWORD, now=start + timedelta(minutes=16)) == user
    db.refresh(user)
    assert user.failed_login_attempts == 0 and user.locked_until is None


def test_all_failure_reasons_look_the_same(client, make_user, three_attempts):
    active = make_user(Role.EMPLOYEE)
    inactive = make_user(Role.EMPLOYEE, is_active=False)
    locked = make_user(Role.EMPLOYEE)
    _fail(client, locked.email, 3)

    responses = [
        _login(client, active.email, WRONG),       # złe hasło
        _login(client, "nikt@example.com"),         # nieznany e-mail
        _login(client, inactive.email),             # konto nieaktywne
        _login(client, locked.email),               # konto zablokowane, poprawne hasło
    ]
    assert {r.status_code for r in responses} == {401}
    assert len({r.json()["detail"] for r in responses}) == 1


def test_unknown_email_leaves_no_trace(client, db):
    before = db.scalar(select(func.count()).select_from(User))
    _login(client, "nikt@example.com", WRONG)
    assert db.scalar(select(func.count()).select_from(User)) == before


def test_admin_password_reset_unlocks_the_account(client, db, make_user, three_attempts):
    admin = make_user(Role.ADMIN)
    user = make_user(Role.EMPLOYEE)
    _fail(client, user.email, 3)

    listed = {u["id"]: u for u in client.get("/api/v1/users", headers=headers_for(admin)).json()}
    assert listed[user.id]["locked_until"] is not None

    r = client.patch(f"/api/v1/users/{user.id}", json={"password": "nowe-haslo-od-admina"}, headers=headers_for(admin))
    assert r.status_code == 200 and r.json()["locked_until"] is None
    assert _login(client, user.email, "nowe-haslo-od-admina").status_code == 200
