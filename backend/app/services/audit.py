"""Czysta logika audit logu: zamiana wartości na JSON i liczenie różnic między stanami encji."""
import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Any

# Wartości tych pól nigdy nie trafiają do logu; zapisujemy tylko fakt zmiany.
SENSITIVE_FIELDS: frozenset[str] = frozenset({"hashed_password"})
MASK = "***"

FieldChange = dict[str, Any]   # {"old": ..., "new": ...}


def to_jsonable(value: Any) -> Any:
    """Sprowadza wartość z modelu do typu, który da się zapisać w kolumnie JSON."""
    if isinstance(value, enum.Enum):
        return value.value   # jak w API ("hardware"), a nie nazwa z bazy ("HARDWARE")
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _mask(value: Any) -> Any:
    return None if value is None else MASK


def diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, FieldChange]:
    """Zwraca tylko pola, które się zmieniły. Pusty `before` oznacza utworzenie encji."""
    changes: dict[str, FieldChange] = {}
    for field in sorted(before.keys() | after.keys()):
        old, new = before.get(field), after.get(field)
        if old == new:
            continue
        if field in SENSITIVE_FIELDS:
            old, new = _mask(old), _mask(new)
        changes[field] = {"old": old, "new": new}
    return changes
