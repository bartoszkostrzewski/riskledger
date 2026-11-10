"""Organizacja nie może zostać bez zarządu: tylko zarząd zatwierdza wnioski o role uprzywilejowane."""
import pytest

from app.cli import __main__ as cli
from app.cli.commands import restore_board_member
from app.models import Role, User
from tests.conftest import headers_for


@pytest.fixture
def admin(make_user):
    return headers_for(make_user(Role.ADMIN))


@pytest.mark.parametrize("change", [{"role": "employee"}, {"is_active": False}])
def test_last_board_member_cannot_be_removed(client, admin, make_user, change):
    # Regresja: admin zmienił jedynego prezesa na Pracownika i nikt nie mógł już zatwierdzić żadnego wniosku.
    board = make_user(Role.BOARD)
    r = client.patch(f"/api/v1/users/{board.id}", json=change, headers=admin)
    assert r.status_code == 409
    assert "jedyny aktywny członek zarządu" in r.json()["detail"]
    me = client.get(f"/api/v1/users/{board.id}", headers=admin).json()
    assert me["role"] == "board" and me["is_active"] is True


def test_board_member_can_be_removed_when_another_remains(client, admin, make_user):
    make_user(Role.BOARD)
    board = make_user(Role.BOARD)
    assert client.patch(f"/api/v1/users/{board.id}", json={"role": "employee"}, headers=admin).status_code == 200


def test_inactive_board_members_do_not_count(client, admin, make_user):
    make_user(Role.BOARD, is_active=False)
    board = make_user(Role.BOARD)
    assert client.patch(f"/api/v1/users/{board.id}", json={"role": "employee"}, headers=admin).status_code == 409


# ───────────────────────────── Awaryjne przywrócenie zarządu (CLI) ─────────────────────────────
def test_restore_board_member_when_there_is_none(db, make_user, monkeypatch, capsys):
    person = make_user(Role.EMPLOYEE, email="prezes@firma.pl")
    monkeypatch.setattr(cli, "SessionLocal", lambda: db)
    assert cli.main(["restore-board-member", "--email", "Prezes@Firma.pl"]) == 0
    assert "Nadano rolę Zarząd: prezes@firma.pl" in capsys.readouterr().out
    # CLI zamyka swoją sesję, więc konto czytamy od nowa.
    assert db.get(User, person.id).role == Role.BOARD


def test_restore_is_refused_when_board_exists(db, make_user):
    make_user(Role.BOARD)
    person = make_user(Role.EMPLOYEE)
    with pytest.raises(ValueError, match="przez wniosek"):
        restore_board_member(db, person.email)


@pytest.mark.parametrize("setup,message", [
    ({"role": Role.ADMIN}, "administratora"),
    ({"role": Role.EMPLOYEE, "is_active": False}, "nieaktywne"),
])
def test_restore_refuses_admin_and_inactive_accounts(db, make_user, setup, message):
    person = make_user(**setup)
    with pytest.raises(ValueError, match=message):
        restore_board_member(db, person.email)


def test_restore_unknown_email_points_to_create_command(db):
    with pytest.raises(ValueError, match="create-board-member"):
        restore_board_member(db, "nikt@firma.pl")


def test_restore_is_audited_as_system(client, db, make_user):
    person = make_user(Role.EMPLOYEE)
    restore_board_member(db, person.email)
    auditor = headers_for(make_user(Role.AUDITOR))
    entry = client.get("/api/v1/audit-log", params={"entity_type": "users", "entity_id": person.id}, headers=auditor).json()[0]
    assert entry["actor_email"] == "system" and entry["changes"]["role"] == {"old": "employee", "new": "board"}
