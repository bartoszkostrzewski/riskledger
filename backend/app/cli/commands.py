"""Operacje wywoływane z CLI, oddzielone od argparse, żeby dało się je testować."""
import getpass
import os

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models  # noqa: F401  (rejestruje wszystkie modele, żeby relacje ORM się rozwiązały)
from app.audit import recorder as audit
from app.audit.models import AuditAction
from app.identity import passwords
from app.identity.models import Role, User
from app.identity.schemas import PASSWORD_MIN_LENGTH, NormalizedEmail
from app.threats.catalog import THREATS
from app.threats.models import Threat


def _create_account(db: Session, email: str, full_name: str, password: str, role: Role) -> User:
    try:
        email = TypeAdapter(NormalizedEmail).validate_python(email)
    except ValidationError as exc:
        raise ValueError(f"Nieprawidłowy e-mail: {email}") from exc
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Hasło musi mieć co najmniej {PASSWORD_MIN_LENGTH} znaków")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ValueError(f"Użytkownik {email} już istnieje")

    user = User(email=email, full_name=full_name, role=role, hashed_password=passwords.hash_password(password))
    db.add(user)
    # Operacja z serwera, poza aplikacją: autorem wpisu jest „system”.
    audit.record(db, actor=None, action=AuditAction.CREATE, entity=user)
    db.commit()
    db.refresh(user)
    return user


def create_admin(db: Session, email: str, full_name: str, password: str) -> User:
    """Pierwszy admin albo awaryjne odzyskanie dostępu (wymaga dostępu do serwera)."""
    return _create_account(db, email, full_name, password, Role.ADMIN)


def create_board_member(db: Session, email: str, full_name: str, password: str) -> User:
    """Pierwszy członek zarządu. Kolejnych dodaje się wnioskiem o rolę zatwierdzanym przez zarząd."""
    active_board = db.scalar(select(User.id).where(User.role == Role.BOARD, User.is_active.is_(True)))
    if active_board is not None:
        raise ValueError("W systemie jest już aktywny członek zarządu. Kolejnych dodaje się przez wniosek o rolę")
    return _create_account(db, email, full_name, password, Role.BOARD)


def seed_threats(db: Session) -> int:
    """Dodaje brakujące zagrożenia z katalogu startowego. Zwraca liczbę dodanych."""
    existing_codes = set(db.scalars(select(Threat.code)))
    existing_names = set(db.scalars(select(Threat.name)))
    # Pomijamy też po nazwie, bo ktoś mógł ręcznie dodać „Pożar” bez kodu (UNIQUE na name).
    new = [
        Threat(**item) for item in THREATS
        if item["code"] not in existing_codes and item["name"] not in existing_names
    ]
    db.add_all(new)
    db.commit()
    return len(new)


def read_password() -> str:
    if env := os.environ.get("RISKLEDGER_ADMIN_PASSWORD"):
        return env
    first = getpass.getpass("Hasło: ")
    if first != getpass.getpass("Powtórz hasło: "):
        raise ValueError("Hasła nie są identyczne")
    return first
