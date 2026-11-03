"""Narzędzia administracyjne uruchamiane z wiersza poleceń.

    docker compose exec backend python -m app.cli create-admin --email admin@firma.pl --name "Anna Nowak"

Hasło jest pobierane interaktywnie (nie trafia do historii poleceń) albo ze zmiennej
RISKLEDGER_ADMIN_PASSWORD, gdy potrzebny jest tryb nieinteraktywny (np. skrypt).
"""
import argparse
import getpass
import os
import sys

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Role, User
from app.schemas import PASSWORD_MIN_LENGTH, NormalizedEmail
from app.services import security


def create_admin(db: Session, email: str, full_name: str, password: str) -> User:
    try:
        email = TypeAdapter(NormalizedEmail).validate_python(email)
    except ValidationError as exc:
        raise ValueError(f"Nieprawidłowy e-mail: {email}") from exc
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Hasło musi mieć co najmniej {PASSWORD_MIN_LENGTH} znaków")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ValueError(f"Użytkownik {email} już istnieje")

    user = User(email=email, full_name=full_name, role=Role.ADMIN, hashed_password=security.hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _read_password() -> str:
    if env := os.environ.get("RISKLEDGER_ADMIN_PASSWORD"):
        return env
    first = getpass.getpass("Hasło: ")
    if first != getpass.getpass("Powtórz hasło: "):
        raise ValueError("Hasła nie są identyczne")
    return first


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create-admin", help="Utwórz konto administratora")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True, help="Imię i nazwisko")
    args = parser.parse_args(argv)

    try:
        with SessionLocal() as db:
            user = create_admin(db, args.email, args.name, _read_password())
    except ValueError as exc:
        print(f"Błąd: {exc}", file=sys.stderr)
        return 1
    print(f"Utworzono administratora {user.email} (id={user.id})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
