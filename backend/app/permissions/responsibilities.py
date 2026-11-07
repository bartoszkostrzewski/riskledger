"""Odpowiedzialności za obiekty i role, które mogą je pełnić."""
import enum

from app.identity.roles import ROLE_LABEL, Role


class Responsibility(str, enum.Enum):
    ASSET_OWNER = "asset_owner"   # asset.owner_id
    RISK_OWNER = "risk_owner"     # risk.risk_owner_id
    ASSIGNEE = "assignee"         # plan.responsible_id


RESPONSIBILITY_LABEL: dict[Responsibility, str] = {
    Responsibility.ASSET_OWNER: "właściciel aktywa",
    Responsibility.RISK_OWNER: "właściciel ryzyka",
    Responsibility.ASSIGNEE: "wykonawca zadania",
}

# admin i auditor nie mogą mieć aktywnych odpowiedzialności (rozdział obowiązków, niezależność audytu).
ELIGIBLE: dict[Responsibility, frozenset[Role]] = {
    Responsibility.ASSET_OWNER: frozenset({Role.EMPLOYEE, Role.RISK_MANAGER, Role.BOARD}),
    Responsibility.RISK_OWNER: frozenset({Role.EMPLOYEE, Role.BOARD}),
    Responsibility.ASSIGNEE: frozenset({Role.EMPLOYEE, Role.RISK_MANAGER}),
}


def can_hold(role: Role, responsibility: Responsibility) -> bool:
    return role in ELIGIBLE[responsibility]


def eligible_label(responsibility: Responsibility) -> str:
    return ", ".join(ROLE_LABEL[r] for r in Role if r in ELIGIBLE[responsibility])
