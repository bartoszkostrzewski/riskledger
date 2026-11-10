import pytest

from app.cli.commands import create_admin, create_board_member
from app.models import Role
from app.identity import security


def test_create_admin(db):
    user = create_admin(db, "Admin@Firma.pl", "Anna Nowak", "bardzo-dlugie-haslo")
    assert user.role == Role.ADMIN
    assert user.email == "admin@firma.pl"
    assert security.verify_password("bardzo-dlugie-haslo", user.hashed_password)
    # Hasło z CLI wpisuje sama osoba, więc nie musi go zmieniać po pierwszym logowaniu.
    assert user.must_change_password is False


@pytest.mark.parametrize("email,password", [("admin@firma.pl", "krotkie"), ("nie-email", "bardzo-dlugie-haslo")])
def test_create_admin_validates_input(db, email, password):
    with pytest.raises(ValueError):
        create_admin(db, email, "Anna Nowak", password)


def test_create_admin_refuses_duplicate(db):
    create_admin(db, "admin@firma.pl", "Anna Nowak", "bardzo-dlugie-haslo")
    with pytest.raises(ValueError, match="już istnieje"):
        create_admin(db, "admin@firma.pl", "Ktoś Inny", "inne-dlugie-haslo")


def test_cli_accounts_are_audited_as_system(db):
    from app.audit.models import AuditLog

    user = create_admin(db, "root@firma.pl", "Awaryjny Admin", "bardzo-dlugie-haslo")
    [entry] = db.query(AuditLog).all()
    assert entry.actor_id is None and entry.actor_email == "system"
    assert entry.entity_type == "users" and entry.entity_id == user.id


def test_create_first_board_member(db):
    user = create_board_member(db, "prezes@firma.pl", "Jan Prezes", "bardzo-dlugie-haslo")
    assert user.role == Role.BOARD


def test_second_board_member_requires_request(db):
    create_board_member(db, "prezes@firma.pl", "Jan Prezes", "bardzo-dlugie-haslo")
    with pytest.raises(ValueError, match="wniosek"):
        create_board_member(db, "wiceprezes@firma.pl", "Anna Wice", "bardzo-dlugie-haslo")
