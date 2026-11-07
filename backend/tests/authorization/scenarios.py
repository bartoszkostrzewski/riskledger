"""Macierz uprawnień jako DANE: (akcja, podstawa, stan obiektu) → role, którym wolno.

Z tej tabeli pytest generuje scenariusze dla KAŻDEJ roli: role spoza zbioru dostają DENY.
Zmiana reguły dostępu = świadoma zmiana w tym pliku (widoczna w diffie i w przeglądzie).

basis:
  "none"        – użytkownik nie ma odpowiedzialności za obiekt (np. cudze aktywo)
  "asset_owner" – użytkownik jest właścicielem aktywa
state:
  "active" / "archived"
"""
from dataclasses import dataclass

from app.identity.roles import Role
from app.permissions import Action

A, RM, AO, B = Role.ADMIN, Role.RISK_MANAGER, Role.ASSET_OWNER, Role.BOARD
ALL = frozenset(Role)
# Rola „zwykłego” właściciela aktywa w świecie testowym (inne konto niż pytające).
OWNER_ROLE = AO


@dataclass(frozen=True)
class Rule:
    action: Action
    allowed: frozenset[Role]
    basis: str = "none"
    state: str = "active"
    # Kod HTTP przy odmowie: 403, albo 404, gdy obiekt jest poza zakresem odczytu (nie zdradzamy istnienia).
    deny_status: int = 403


def r(action: Action, *allowed: Role, basis: str = "none", state: str = "active", deny_status: int = 403) -> Rule:
    return Rule(action, frozenset(allowed), basis, state, deny_status)


RULES: list[Rule] = [
    # ── Konta ──
    r(Action.USER_LIST, A),
    r(Action.USER_READ, A),
    r(Action.USER_CREATE, A),
    r(Action.USER_UPDATE, A),

    # ── Aktywa ──
    r(Action.ASSET_LIST, *ALL),
    r(Action.ASSET_LIST_ARCHIVED, *ALL),
    r(Action.ASSET_READ, *ALL),
    r(Action.ASSET_READ, *ALL, state="archived"),
    r(Action.ASSET_READ, *ALL, basis="asset_owner"),
    r(Action.ASSET_CREATE, A, RM),                          # na kogoś innego
    r(Action.ASSET_CREATE, A, RM, AO, basis="asset_owner"),  # na siebie
    r(Action.ASSET_UPDATE, A, RM),
    r(Action.ASSET_UPDATE, A, RM, AO, basis="asset_owner"),
    r(Action.ASSET_CHANGE_OWNER, A, RM),
    r(Action.ASSET_CHANGE_OWNER, A, RM, basis="asset_owner"),
    r(Action.ASSET_ARCHIVE, A, RM),
    r(Action.ASSET_ARCHIVE, A, RM, basis="asset_owner"),
    r(Action.ASSET_RESTORE, A, RM, state="archived"),
    r(Action.ASSET_RESTORE, A, RM, basis="asset_owner", state="archived"),

    # ── Zagrożenia ──
    r(Action.THREAT_LIST, *ALL),
    r(Action.THREAT_LIST_ARCHIVED, *ALL),
    r(Action.THREAT_READ, *ALL),
    r(Action.THREAT_READ, *ALL, state="archived"),
    r(Action.THREAT_CREATE, A, RM),
    r(Action.THREAT_UPDATE, A, RM),
    r(Action.THREAT_ARCHIVE, A, RM),
    r(Action.THREAT_RESTORE, A, RM, state="archived"),

    # ── Audit log ──
    r(Action.AUDIT_READ, A, RM),
]


@dataclass(frozen=True)
class Scenario:
    role: Role
    action: Action
    basis: str
    state: str
    allowed: bool
    deny_status: int

    @property
    def id(self) -> str:
        verdict = "ALLOW" if self.allowed else "DENY"
        return f"{self.role.value}-{self.action.value}-{self.basis}-{self.state}-{verdict}"


SCENARIOS: list[Scenario] = [
    Scenario(role, rule.action, rule.basis, rule.state, role in rule.allowed, rule.deny_status)
    for rule in RULES
    for role in Role
]
