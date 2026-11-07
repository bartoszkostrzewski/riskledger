import pytest

from app.cli.commands import create_admin
from app.models import Role
from app.identity import passwords


def test_create_admin(db):
    user = create_admin(db, "Admin@Firma.pl", "Anna Nowak", "bardzo-dlugie-haslo")
    assert user.role == Role.ADMIN
    assert user.email == "admin@firma.pl"
    assert passwords.verify_password("bardzo-dlugie-haslo", user.hashed_password)


@pytest.mark.parametrize("email,password", [("admin@firma.pl", "krotkie"), ("nie-email", "bardzo-dlugie-haslo")])
def test_create_admin_validates_input(db, email, password):
    with pytest.raises(ValueError):
        create_admin(db, email, "Anna Nowak", password)


def test_create_admin_refuses_duplicate(db):
    create_admin(db, "admin@firma.pl", "Anna Nowak", "bardzo-dlugie-haslo")
    with pytest.raises(ValueError, match="już istnieje"):
        create_admin(db, "admin@firma.pl", "Ktoś Inny", "inne-dlugie-haslo")
