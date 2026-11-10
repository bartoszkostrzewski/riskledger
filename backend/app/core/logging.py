"""Log techniczny i bezpieczeństwa: JSON na stdout (czyta go admin przez `docker compose logs backend`).

Zapisujemy wyłącznie metadane: metodę, szablon ścieżki, status, czas, id użytkownika i id żądania.
Nigdy treści żądań, query stringów, haseł, tokenów, e-maili ani diffów – to nie jest audit log,
tylko diagnostyka, do której ma dostęp administrator bez wglądu w dane biznesowe.
"""
import json
import logging
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import Request, Response

request_logger = logging.getLogger("app.request")
security_logger = logging.getLogger("app.security")

REQUEST_ID_HEADER = "X-Request-ID"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def log_event(logger: logging.Logger, level: int, event: str, **fields: Any) -> None:
    """Zdarzenie z polami strukturalnymi. Przekazuj tylko identyfikatory i metadane, nigdy danych osobowych."""
    logger.log(level, event, extra={"fields": fields})


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Log dostępu uvicorna zapisuje pełny adres z query stringiem i IP klienta; żądania loguje middleware poniżej.
    logging.getLogger("uvicorn.access").disabled = True


def _route_template(request: Request) -> str:
    # Szablon (/api/v1/assets/{asset_id}) zamiast konkretnego adresu: grupuje żądania i nie niesie parametrów.
    route = request.scope.get("route")
    return getattr(route, "path", None) or request.url.path


async def request_logging(request: Request, call_next) -> Response:
    request_id = uuid.uuid4().hex
    started = time.perf_counter()
    fields: dict[str, Any] = {"method": request.method, "request_id": request_id}
    try:
        response = await call_next(request)
    except Exception:
        fields.update(path=_route_template(request), user_id=getattr(request.state, "user_id", None),
                      duration_ms=round((time.perf_counter() - started) * 1000, 1))
        request_logger.exception("request_failed", extra={"fields": fields})
        raise

    fields.update(
        path=_route_template(request),
        status=response.status_code,
        duration_ms=round((time.perf_counter() - started) * 1000, 1),
        user_id=getattr(request.state, "user_id", None),   # ustawia get_authenticated_user
    )
    log_event(request_logger, logging.INFO, "request", **fields)
    if response.status_code == 401:
        event = "login_failed" if fields["path"] == "/api/v1/auth/login" else "unauthorized"
        log_event(security_logger, logging.WARNING, event, **fields)
    elif response.status_code == 403:
        log_event(security_logger, logging.WARNING, "access_denied", **fields)

    response.headers[REQUEST_ID_HEADER] = request_id
    return response
