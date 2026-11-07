"""Czysty silnik uprawnień (bez SQLAlchemy i FastAPI). Jedyne miejsce z regułami dostępu.

    decision = authorize(subject, Action.ASSET_UPDATE, AssetFacts(owner_id=7))
    flags = can(subject, [Action.ASSET_UPDATE, Action.ASSET_ARCHIVE], facts)   # pole `can` w API

`can` liczy się tą samą funkcją co autoryzacja, ale to tylko wskazówka dla UI: zapis autoryzuje się ponownie.
"""
from collections.abc import Iterable
from typing import Any

from app.permissions.actions import Action
from app.permissions.decision import Decision, allow, deny
from app.permissions.facts import (
    AssetFacts, Facts, RoleGrantFacts, RoleRequestFacts, Subject, ThreatFacts, UserFacts,
)
from app.permissions.policies import POLICIES

__all__ = [
    "Action", "Decision", "Subject", "AssetFacts", "ThreatFacts", "UserFacts", "RoleGrantFacts",
    "RoleRequestFacts", "Facts",
    "authorize", "can", "allow", "deny",
]


def authorize(subject: Subject, action: Action, facts: Any = None) -> Decision:
    if not subject.is_active:
        return deny("Konto jest nieaktywne")
    rule = POLICIES.get(action)
    if rule is None:
        # Domyślnie odmowa: nowa akcja bez reguły nie może być przypadkiem dozwolona.
        return deny(f"Brak reguły dla operacji {action.value}")
    return rule(subject, facts)


def can(subject: Subject, actions: Iterable[Action], facts: Any = None) -> dict[str, bool]:
    return {action.value: authorize(subject, action, facts).allowed for action in actions}
