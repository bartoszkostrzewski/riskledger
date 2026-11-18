"""Wyjątki domenowe rzucane przez serwisy i ich zamiana na odpowiedzi HTTP.

Serwisy nie znają FastAPI: rzucają te wyjątki, a main.py rejestruje handler.
`ensure()` łączy silnik uprawnień z serwisami: decyzja odmowna → Forbidden (403) albo NotFound (404).
"""
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import permissions
from app.permissions import Action, Decision, Subject


class DomainError(Exception):
    status_code = 400

    def __init__(self, detail: str, **extra: Any):
        super().__init__(detail)
        self.detail = detail
        self.extra = extra


class BadRequest(DomainError):
    status_code = 400


class Forbidden(DomainError):
    """Odmowa z wyjaśnieniem, kto może wykonać operację."""
    status_code = 403


class NotFound(DomainError):
    status_code = 404


class Conflict(DomainError):
    """Stan obiektu nie pozwala na operację; `conflicts` może zawierać listę rzeczy do rozwiązania."""
    status_code = 409


class Unprocessable(DomainError):
    """Dane poprawne składniowo, ale niezgodne z regułą domenową; `field` wskazuje pole formularza."""
    status_code = 422


def ensure(subject: Subject, action: Action, facts: Any = None, *, not_found: str = "Nie znaleziono obiektu") -> Decision:
    decision = permissions.authorize(subject, action, facts)
    if decision:
        return decision
    if decision.hide:
        # Obiekt spoza zakresu odczytu: odpowiadamy jak przy braku obiektu, żeby nie zdradzać jego istnienia.
        raise NotFound(not_found)
    raise Forbidden(decision.reason)


def install(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _handle(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, **exc.extra})
