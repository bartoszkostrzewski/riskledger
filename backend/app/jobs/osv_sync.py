"""Zadanie w tle: codzienne sprawdzanie pakietów aktywów w OSV.dev (osobny kontener, ten sam obraz co backend).

    python -m app.jobs.osv_sync            # pętla: sprawdzenie co OSV_SYNC_INTERVAL_HOURS godzin
    python -m app.jobs.osv_sync --once     # jedno sprawdzenie (np. z harmonogramu systemu albo ręcznie)

Migracje uruchamia backend; zadanie tylko czeka, aż baza będzie w aktualnej wersji, żeby dwa procesy
nie migrowały jej naraz. Błąd jednego przebiegu (np. brak sieci) nie zatrzymuje pętli.
"""
import argparse
import logging
import sys
import time
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from app import models  # noqa: F401  (rejestruje wszystkie modele – relacje między modułami)
from app.assets import vulnerabilities
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.logging import configure_logging, log_event

log = logging.getLogger("app.jobs.osv_sync")
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def schema_is_current() -> bool:
    head = ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_current_head()
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision() == head


def wait_for_schema(timeout_seconds: int = 600, step: int = 10) -> None:
    waited = 0
    while not schema_is_current():
        if waited >= timeout_seconds:
            raise SystemExit("Baza nie jest w aktualnej wersji (migracje backendu) – przerywam")
        time.sleep(step)
        waited += step


def run_once() -> vulnerabilities.ScanSummary | None:
    if not settings.osv_enabled:
        log_event(log, logging.INFO, "osv_sync_disabled")
        return None
    with SessionLocal() as db:
        summary = vulnerabilities.scan_all(db)
    log_event(log, logging.WARNING if summary.error else logging.INFO, "osv_sync_finished",
              components=summary.components, vulnerabilities=summary.vulnerabilities, fetched=summary.fetched,
              error=summary.error)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.jobs.osv_sync")
    parser.add_argument("--once", action="store_true", help="Jedno sprawdzenie i koniec")
    args = parser.parse_args(argv)
    configure_logging()
    wait_for_schema()
    while True:
        try:
            run_once()
        except Exception:   # noqa: BLE001 – pojedynczy nieudany przebieg nie może zatrzymać zadania
            log.exception("osv_sync_failed")
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(settings.osv_sync_interval_hours * 3600)


if __name__ == "__main__":
    sys.exit(main())
