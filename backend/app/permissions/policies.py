"""Reguły dostępu: rola → podstawa (odpowiedzialność za obiekt) → warunki.

Każda reguła dostaje fakty o obiekcie albo None. None oznacza pytanie „czy w ogóle możesz to zrobić”
(np. czy pokazać przycisk „Dodaj”); reguły z podstawą w odpowiedzialności odpowiadają wtedy optymistycznie.
"""
from collections.abc import Callable
from typing import Any

from app.identity.roles import ROLE_LABEL, Role
from app.permissions.actions import Action
from app.permissions.decision import Decision, allow, deny
from app.permissions.facts import AssetFacts, Subject

Rule = Callable[[Subject, Any], Decision]

A, RM, AO, B = Role.ADMIN, Role.RISK_MANAGER, Role.ASSET_OWNER, Role.BOARD
ALL_ROLES = tuple(Role)


def who(*roles: Role) -> str:
    return " lub ".join(ROLE_LABEL[r] for r in roles)


def roles(*allowed: Role) -> Rule:
    """Reguła wyłącznie na podstawie roli."""
    def rule(subject: Subject, _facts: Any) -> Decision:
        if subject.role in allowed:
            return allow("role")
        return deny(f"Brak uprawnień. Tę operację wykonuje: {who(*allowed)}")
    return rule


# ───────────────────────────── Aktywa ─────────────────────────────
ASSET_CURATORS = (A, RM)


def asset_create(subject: Subject, facts: AssetFacts | None) -> Decision:
    if subject.role in ASSET_CURATORS:
        return allow("role")
    if subject.role == AO:
        # Właściciel aktywa rejestruje aktywa tylko na siebie; przypisanie komuś innemu to zadanie admina/RM.
        if facts is None or facts.owner_id == subject.id:
            return allow("asset_owner")
        return deny("Możesz rejestrować aktywa tylko na siebie")
    return deny(f"Brak uprawnień. Tę operację wykonuje: {who(A, RM, AO)}")


def asset_update(subject: Subject, facts: AssetFacts | None) -> Decision:
    if subject.role in ASSET_CURATORS:
        return allow("role")
    if subject.role == AO:
        if facts is None or facts.owner_id == subject.id:
            return allow("asset_owner")
        return deny("Możesz edytować tylko własne aktywa")
    return deny(f"Brak uprawnień. Tę operację wykonuje: {who(A, RM, AO)}")


def asset_change_owner(subject: Subject, _facts: AssetFacts | None) -> Decision:
    if subject.role in ASSET_CURATORS:
        return allow("role")
    return deny("Zmianę właściciela aktywa wykonuje admin lub Risk Manager")


POLICIES: dict[Action, Rule] = {
    # Konta: tylko administrator.
    Action.USER_LIST: roles(A),
    Action.USER_READ: roles(A),
    Action.USER_CREATE: roles(A),
    Action.USER_UPDATE: roles(A),

    # Aktywa: odczyt dla wszystkich; wycofanie z ewidencji zmienia obraz ryzyka całej organizacji, więc admin albo RM.
    Action.ASSET_LIST: roles(*ALL_ROLES),
    Action.ASSET_LIST_ARCHIVED: roles(*ALL_ROLES),
    Action.ASSET_READ: roles(*ALL_ROLES),
    Action.ASSET_CREATE: asset_create,
    Action.ASSET_UPDATE: asset_update,
    Action.ASSET_CHANGE_OWNER: asset_change_owner,
    Action.ASSET_ARCHIVE: roles(*ASSET_CURATORS),
    Action.ASSET_RESTORE: roles(*ASSET_CURATORS),

    # Zagrożenia: katalog wspólny dla całej organizacji, zmienia go admin albo RM.
    Action.THREAT_LIST: roles(*ALL_ROLES),
    Action.THREAT_LIST_ARCHIVED: roles(*ALL_ROLES),
    Action.THREAT_READ: roles(*ALL_ROLES),
    Action.THREAT_CREATE: roles(A, RM),
    Action.THREAT_UPDATE: roles(A, RM),
    Action.THREAT_ARCHIVE: roles(A, RM),
    Action.THREAT_RESTORE: roles(A, RM),

    Action.AUDIT_READ: roles(A, RM),
}
