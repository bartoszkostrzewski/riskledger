"""Łącznik silnika uprawnień z serwisami: decyzja odmowna → wyjątek domenowy (403 albo 404)."""
from typing import Any

from app import permissions
from app.core.errors import Forbidden, NotFound
from app.permissions import Action, Decision, Subject


def ensure(subject: Subject, action: Action, facts: Any = None, *, not_found: str = "Nie znaleziono obiektu") -> Decision:
    decision = permissions.authorize(subject, action, facts)
    if decision:
        return decision
    if decision.hide:
        # Obiekt spoza zakresu odczytu: odpowiadamy jak przy braku obiektu, żeby nie zdradzać jego istnienia.
        raise NotFound(not_found)
    raise Forbidden(decision.reason)
