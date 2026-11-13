"""Cykl ustalenia audytowego: dozwolone przejścia statusów (czysty moduł, statusy jako tekst).

open → action_planned → action_done → closed; odrzucenie wykonania: action_done → action_planned.
Ustalenia niewymagające działania (obserwacja, możliwość doskonalenia, dobra praktyka) można zamknąć od razu.
"""

OPEN, ACTION_PLANNED, ACTION_DONE, CLOSED = "open", "action_planned", "action_done", "closed"

# Niezgodność wymaga działania korygującego; pozostałe klasyfikacje – nie.
REQUIRES_ACTION = frozenset({"major_nonconformity", "minor_nonconformity"})

TRANSITIONS: dict[str, frozenset[str]] = {
    OPEN: frozenset({ACTION_PLANNED, CLOSED}),
    ACTION_PLANNED: frozenset({ACTION_PLANNED, ACTION_DONE}),   # ponowne zaplanowanie: zmiana działania lub terminu
    ACTION_DONE: frozenset({CLOSED, ACTION_PLANNED}),           # zamknięcie albo odrzucenie wykonania
    CLOSED: frozenset(),
}

STATUS_LABEL = {
    OPEN: "otwarte", ACTION_PLANNED: "działanie zaplanowane", ACTION_DONE: "działanie wykonane", CLOSED: "zamknięte",
}


class FindingTransitionError(ValueError):
    pass


def requires_action(classification: str) -> bool:
    return classification in REQUIRES_ACTION


def check_transition(current: str, target: str, classification: str) -> None:
    if target not in TRANSITIONS[current]:
        raise FindingTransitionError(
            f"Niedozwolona zmiana statusu ustalenia: {STATUS_LABEL[current]} → {STATUS_LABEL[target]}"
        )
    if current == OPEN and target == CLOSED and requires_action(classification):
        raise FindingTransitionError(
            "Niezgodność zamyka się dopiero po wykonaniu działania korygującego"
        )
