"""Fakty, na podstawie których silnik podejmuje decyzję. Ładuje je serwis z bazy, silnik ich nie pobiera."""
from dataclasses import dataclass

from app.identity.roles import Role


@dataclass(frozen=True)
class Subject:
    """Kto pyta. Rola i aktywność pochodzą z bazy z bieżącego żądania, nie z tokenu."""
    id: int
    role: Role
    is_active: bool = True


@dataclass(frozen=True)
class AssetFacts:
    owner_id: int | None
    archived: bool = False


@dataclass(frozen=True)
class ThreatFacts:
    archived: bool = False


@dataclass(frozen=True)
class UserFacts:
    id: int
    role: Role
    is_active: bool = True


@dataclass(frozen=True)
class RoleGrantFacts:
    """Nadanie roli `role` osobie `target_id` (tworzenie konta albo zmiana roli)."""
    target_id: int | None
    role: Role


@dataclass(frozen=True)
class RoleRequestFacts:
    target_id: int
    requested_role: Role
    pending: bool = True
    # Liczba INNYCH aktywnych członków zarządu – potrzebna do wyjątku jednoosobowego zarządu.
    other_board_members: int = 1
    governance_confirmed: bool = False


Facts = AssetFacts | ThreatFacts | UserFacts | RoleGrantFacts | RoleRequestFacts
