"""Zadanie w tle: codzienny punkt kontrolny audit logu ze znacznikiem czasu RFC 3161 (osobny kontener, obraz backendu).

    python -m app.jobs.audit_checkpoint            # pętla: punkt co AUDIT_CHECKPOINT_INTERVAL_HOURS godzin
    python -m app.jobs.audit_checkpoint --once     # jeden punkt (np. z harmonogramu systemu albo ręcznie)

Jak osv_sync: migracje robi backend, zadanie czeka na aktualny schemat. Niedostępny TSA daje punkt
`tsa_failed` (zapisany, z przyczyną) – następny przebieg próbuje znowu. Uszkodzony łańcuch: punkt nie powstaje.
"""
import argparse
import logging
import sys
import time

from app import models  # noqa: F401  (rejestruje wszystkie modele – relacje między modułami)
from app.audit import checkpoints
from app.audit.models import CheckpointStatus
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging, log_event
from app.jobs.osv_sync import wait_for_schema

log = logging.getLogger("app.jobs.audit_checkpoint")


def run_once() -> CheckpointStatus | None:
    if not settings.audit_checkpoint_enabled:
        log_event(log, logging.INFO, "audit_checkpoint_disabled")
        return None
    with SessionLocal() as db:
        checkpoint, _files = checkpoints.create(db)
    return checkpoint.status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.jobs.audit_checkpoint")
    parser.add_argument("--once", action="store_true", help="Jeden punkt kontrolny i koniec")
    args = parser.parse_args(argv)
    configure_logging()
    wait_for_schema()
    while True:
        status = None
        try:
            status = run_once()
        except Exception:   # noqa: BLE001 – pojedynczy nieudany przebieg nie może zatrzymać zadania
            log.exception("audit_checkpoint_failed")
            if args.once:
                return 1
        if args.once:
            return 2 if status == CheckpointStatus.TSA_FAILED else 0
        time.sleep(settings.audit_checkpoint_interval_hours * 3600)


if __name__ == "__main__":
    sys.exit(main())
