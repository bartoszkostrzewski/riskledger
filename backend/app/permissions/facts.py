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


Facts = AssetFacts | ThreatFacts | UserFacts
