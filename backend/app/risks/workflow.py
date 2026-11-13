"""Cykl życia ryzyka: dozwolone przejścia statusów i warunki zamknięcia. Czysty moduł (statusy jako tekst).

identified → assessed → treating ⇄ assessed (zmiana strategii), dalej accepted albo closed.
Zamknięte ryzyko jest tylko do odczytu.
"""
from collections.abc import Iterable
from datetime import date

IDENTIFIED, ASSESSED, TREATING, ACCEPTED, CLOSED = "identified", "assessed", "treating", "accepted", "closed"

TRANSITIONS: dict[str, frozenset[str]] = {
    IDENTIFIED: frozenset({ASSESSED, CLOSED}),
    # assessed → assessed: nowa ocena albo wybór strategii akceptacji (czeka na decyzję o akceptacji).
    ASSESSED: frozenset({ASSESSED, TREATING, ACCEPTED, CLOSED}),
    TREATING: frozenset({TREATING, ASSESSED, CLOSED}),
    # accepted → accepted: nowa akceptacja po przeglądzie albo wygaśnięciu; → assessed: cofnięcie akceptacji.
    ACCEPTED: frozenset({ACCEPTED, ASSESSED, CLOSED}),
    CLOSED: frozenset(),
}

STATUS_LABEL = {
    IDENTIFIED: "zidentyfikowane", ASSESSED: "ocenione", TREATING: "w postępowaniu",
    ACCEPTED: "zaakceptowane", CLOSED: "zamknięte",
}

# Powody zamknięcia.
NO_LONGER_EXISTS, REDUCED, ACCEPTED_REASON = "no_longer_exists", "reduced", "accepted"
CLOSE_REASONS = (NO_LONGER_EXISTS, REDUCED, ACCEPTED_REASON)


class TransitionError(ValueError):
    pass


def check_transition(current: str, target: str) -> None:
    if target not in TRANSITIONS[current]:
        raise TransitionError(
            f"Niedozwolona zmiana statusu ryzyka: {STATUS_LABEL[current]} → {STATUS_LABEL[target]}"
        )


def close_blockers(
    reason: str, *, status: str, plan_statuses: Iterable[str], residual_score: int | None, appetite: int,
    acceptance_valid: bool = False,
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
    if reason == ACCEPTED_REASON:
        if status != ACCEPTED or not acceptance_valid:
            blockers.append("Zamknąć jako zaakceptowane można ryzyko z ważną akceptacją")
        if open_plans:
            blockers.append(f"Niezakończone zadania: {open_plans}")
        return blockers
    raise ValueError(f"Nieznany powód zamknięcia: {reason}")


# ───────────────────────────── Akceptacja ─────────────────────────────
def accepted_score(score: int, residual_score: int | None) -> int:
    """Akceptuje się ryzyko, które zostaje: szczątkowe, a bez oceny szczątkowej – nieodłączne."""
    return residual_score if residual_score is not None else score


def effective_acceptance_status(status: str, valid_until: date, today: date) -> str:
    """Wygaśnięcie liczone z daty przy odczycie – nie potrzeba zadania w tle, żeby status był prawdziwy."""
    if status in ("valid", "review_required") and valid_until < today:
        return "expired"
    return status


def review_after_assessment(accepted: int, new_score: int) -> str | None:
    """Wzrost oceny po akceptacji wymaga ponownej decyzji."""
    if new_score > accepted:
        return f"Ocena wzrosła z {accepted} do {new_score} po akceptacji"
    return None


def review_after_appetite(accepted: int, within_appetite: bool, new_appetite: int) -> str | None:
    """Nowy apetyt: akceptacja w granicach starego apetytu, która je teraz przekracza, wraca do decyzji.

    Akceptacje ponad apetytem (decyzja zarządu) już świadomie przekraczały tolerancję – zostają ważne.
    """
    if within_appetite and accepted > new_appetite:
        return f"Nowy apetyt ({new_appetite}) jest niższy niż zaakceptowany wynik ({accepted})"
    return None


def treating_blocker(above_appetite: bool, active_plans: int) -> str | None:
    """Reguła apetytu: ryzyko ponad apetytem przechodzi do realizacji strategii tylko z planem."""
    if above_appetite and active_plans == 0:
        return "Ryzyko jest ponad apetytem – przed wyborem strategii Risk Manager musi dodać co najmniej jedno zadanie"
    return None
