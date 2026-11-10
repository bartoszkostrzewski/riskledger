"""Operacje wywoływane z CLI, oddzielone od argparse, żeby dało się je testować."""
import getpass
import os
from datetime import datetime, timezone

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models  # noqa: F401  (rejestruje wszystkie modele, żeby relacje ORM się rozwiązały)
from app.audit import chain
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.errors import Conflict
from app.identity import security
from app.identity.models import Role, User
from app.identity.service import ensure_responsibilities_allow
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

    user = User(email=email, full_name=full_name, role=role, hashed_password=security.hash_password(password))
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


def restore_board_member(db: Session, email: str) -> User:
    """Awaryjnie nadaje rolę Zarząd istniejącemu, aktywnemu kontu – tylko gdy w systemie nie ma żadnego zarządu.

    Bez zarządu nie da się zatwierdzić żadnego wniosku o rolę, więc aplikacja sama nie wyjdzie z tego stanu.
    Wymaga dostępu do serwera, a w audit logu autorem jest „system”.
    """
    if db.scalar(select(User.id).where(User.role == Role.BOARD, User.is_active.is_(True))) is not None:
        raise ValueError("W systemie jest aktywny członek zarządu. Rolę nadaje się przez wniosek o rolę")
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise ValueError(f"Nie ma konta {email}. Nowe konto zarządu utworzysz komendą create-board-member")
    if not user.is_active:
        raise ValueError(f"Konto {user.email} jest nieaktywne")
    if user.role == Role.ADMIN:
        # Rozdział obowiązków: zarządzający kontami nie zatwierdza ról.
        raise ValueError("Konto administratora nie może pełnić roli Zarząd")
    try:
        ensure_responsibilities_allow(db, user, new_role=Role.BOARD, deactivate=False)
    except Conflict as exc:
        raise ValueError(exc.detail) from exc
    before = audit.snapshot(user)
    user.role = Role.BOARD
    audit.record(db, actor=None, action=AuditAction.UPDATE, entity=user, before=before)
    db.commit()
    return user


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


def audit_checkpoint(db: Session) -> dict:
    """Przelicza łańcuch audit logu i zwraca checkpoint do zapisania poza systemem (np. w raporcie audytora).

    Później porównuje się go z `GET /api/v1/audit-log/verify?checkpoint_entry_id=...&checkpoint_hash=...`.
    """
    result = audit.verify_chain(db)
    return {
        "algorithm": chain.ALGORITHM,
        "hash_version": chain.HASH_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "entries": result.entries_checked,
        "last_entry_id": result.last_entry_id,
        "chain_hash": result.chain_hash,
        "chain_valid": result.valid,
        "first_broken_id": result.first_broken_id,
        "reason": result.reason,
    }


def read_password() -> str:
    if env := os.environ.get("RISKLEDGER_ADMIN_PASSWORD"):
        return env
    first = getpass.getpass("Hasło: ")
    if first != getpass.getpass("Powtórz hasło: "):
        raise ValueError("Hasła nie są identyczne")
    return first
