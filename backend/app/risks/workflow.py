"""Cykl życia ryzyka: dozwolone przejścia statusów i warunki zamknięcia. Czysty moduł (statusy jako tekst).

identified → assessed → treating ⇄ assessed (zmiana strategii), dalej accepted albo closed.
Zamknięte ryzyko jest tylko do odczytu.
"""
from collections.abc import Iterable

IDENTIFIED, ASSESSED, TREATING, ACCEPTED, CLOSED = "identified", "assessed", "treating", "accepted", "closed"

TRANSITIONS: dict[str, frozenset[str]] = {
    IDENTIFIED: frozenset({ASSESSED, CLOSED}),
    # assessed → assessed: nowa ocena albo wybór akceptacji (czeka na decyzję o akceptacji).
    ASSESSED: frozenset({ASSESSED, TREATING, CLOSED}),
    TREATING: frozenset({TREATING, ASSESSED, CLOSED}),
    ACCEPTED: frozenset({ASSESSED, CLOSED}),
    CLOSED: frozenset(),
}

STATUS_LABEL = {
    IDENTIFIED: "zidentyfikowane", ASSESSED: "ocenione", TREATING: "w postępowaniu",
    ACCEPTED: "zaakceptowane", CLOSED: "zamknięte",
}

# Powody zamknięcia. „accepted” dojdzie razem z akceptacją ryzyka.
NO_LONGER_EXISTS, REDUCED = "no_longer_exists", "reduced"
CLOSE_REASONS = (NO_LONGER_EXISTS, REDUCED)


class TransitionError(ValueError):
    pass


def check_transition(current: str, target: str) -> None:
    if target not in TRANSITIONS[current]:
        raise TransitionError(
            f"Niedozwolona zmiana statusu ryzyka: {STATUS_LABEL[current]} → {STATUS_LABEL[target]}"
        )


def close_blockers(
    reason: str, *, status: str, plan_statuses: Iterable[str], residual_score: int | None, appetite: int,
) -> list[str]:
    """Niespełnione warunki zamknięcia (pusta lista = można zamknąć)."""
    if status == CLOSED:
        return ["Ryzyko jest już zamknięte"]
    plans = list(plan_statuses)
    # Anulowane zadania nie są ani otwarte, ani nie potwierdzają redukcji.
    open_plans = sum(s not in ("verified", "cancelled") for s in plans)
    verified = sum(s == "verified" for s in plans)
    blockers: list[str] = []
    if reason == NO_LONGER_EXISTS:
        # Otwarte zadania musiałyby zawisnąć na zamkniętym ryzyku.
        if open_plans:
            blockers.append(f"Ryzyko ma niezakończone zadania ({open_plans}); zweryfikuj je albo anuluj")
        return blockers
    if reason == REDUCED:
        if status != TREATING:
            blockers.append("Zamknąć jako zredukowane można ryzyko w postępowaniu (wybrana strategia inna niż akceptacja)")
        if not verified:
            blockers.append("Brak zweryfikowanych zadań – redukcję potwierdzają zweryfikowane plany mitygacji")
        if open_plans:
            blockers.append(f"Niezakończone zadania: {open_plans}")
        if residual_score is None:
            blockers.append("Brak oceny szczątkowej – Risk Manager ocenia ryzyko po wdrożeniu zabezpieczeń")
        elif residual_score > appetite:
            blockers.append(
                f"Ryzyko szczątkowe ({residual_score}) jest ponad apetytem ({appetite}) – wymaga dalszej redukcji "
                "albo akceptacji"
            )
        return blockers
    raise ValueError(f"Nieznany powód zamknięcia: {reason}")
