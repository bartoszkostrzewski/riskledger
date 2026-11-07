"""Wyjątki domenowe rzucane przez serwisy i ich zamiana na odpowiedzi HTTP.

Serwisy nie znają FastAPI: rzucają te wyjątki, a main.py rejestruje handler.
"""
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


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
    status_code = 422


def install(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _handle(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, **exc.extra})
