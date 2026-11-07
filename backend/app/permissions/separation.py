"""Rozdział obowiązków: nikt nie zatwierdza własnej pracy; wyjątki tylko gdy brak drugiej osoby (jedyny RM, jednoosobowy zarząd).

Wyjątek nie jest „furtką”: decyzja dozwolona jako wyjątek niesie oznaczenie `exception`,
które serwis zapisuje przy rekordzie, a audytor widzi w kolejce wyjątków.
"""
from app.identity.roles import Role
from app.permissions.decision import Decision, allow, deny
from app.permissions.facts import RoleRequestFacts, Subject

GOVERNANCE_EXCEPTION = "governance"


def decide_own_role_request(subject: Subject, facts: RoleRequestFacts) -> Decision:
    """Członek zarządu rozpatruje wniosek dotyczący jego samego."""
    if facts.other_board_members > 0:
        return deny("Wniosek dotyczący Ciebie rozpatruje inny członek zarządu")
    if not facts.governance_confirmed:
        return deny(
            "Jesteś jedynym członkiem zarządu. Rozpatrzenie wniosku dotyczącego Ciebie wymaga jawnego "
            "potwierdzenia wyjątku governance (governance_exception) i uzasadnienia, np. uchwały wspólników"
        )
    return allow("role", exception=GOVERNANCE_EXCEPTION)


def decide_role_request(subject: Subject, facts: RoleRequestFacts | None) -> Decision:
    if subject.role != Role.BOARD:
        return deny("Wnioski o role uprzywilejowane rozpatruje członek zarządu")
    if facts is None:
        return allow("role")
    if not facts.pending:
        return deny("Wniosek został już rozpatrzony")
    if facts.target_id == subject.id:
        return decide_own_role_request(subject, facts)
    return allow("role")
