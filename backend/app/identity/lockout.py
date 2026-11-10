"""Czasowa blokada konta po serii nieudanych logowań – czysta logika, czas podawany z zewnątrz.

Po `max_attempts` nieudanych próbach konto jest zablokowane na `lock_minutes`. W trakcie blokady
kolejne próby (także z poprawnym hasłem) są odrzucane i nie wydłużają blokady; po jej upływie
liczenie zaczyna się od zera. Udane logowanie zeruje licznik.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class LockoutPolicy:
    max_attempts: int = 10
    lock_minutes: int = 15


@dataclass(frozen=True)
class LockoutState:
    failed_attempts: int = 0
    locked_until: datetime | None = None


def is_locked(state: LockoutState, now: datetime) -> bool:
    return state.locked_until is not None and now < state.locked_until


def after_failure(state: LockoutState, now: datetime, policy: LockoutPolicy) -> LockoutState:
    """Stan po nieudanej próbie logowania."""
    if is_locked(state, now):
        # Próby w trakcie blokady nie przedłużają jej – inaczej atakujący mógłby blokować konto bez końca.
        return state
    expired = state.locked_until is not None
    attempts = (0 if expired else state.failed_attempts) + 1
    if attempts >= policy.max_attempts:
        return LockoutState(failed_attempts=0, locked_until=now + timedelta(minutes=policy.lock_minutes))
    return LockoutState(failed_attempts=attempts, locked_until=None)


def after_success() -> LockoutState:
    return LockoutState()
