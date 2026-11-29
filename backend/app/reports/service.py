"""Generowanie raportów: uprawnienie → dane → PDF → wpis w audit logu z hashem pliku, w jednej transakcji."""
import hashlib
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.audit import service as audit
from app.core.errors import ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action
from app.reports import risk_register as risk_register_report
from app.reports.pdf import format_date


@dataclass(frozen=True)
class GeneratedReport:
    content: bytes
    filename: str
    sha256: str


def _finish(db: Session, user: User, report: str, filename: str, content: bytes, details: dict) -> GeneratedReport:
    # Wpis dopiero po udanym wygenerowaniu; bez zapisanego wpisu plik nie wychodzi do użytkownika.
    sha256 = hashlib.sha256(content).hexdigest()
    audit.record_report(db, user, report=report, sha256=sha256, details=details)
    db.commit()
    return GeneratedReport(content, filename, sha256)


def _stamp() -> str:
    return format_date(datetime.now().astimezone()).replace(".", "-")


def risk_register(db: Session, user: User) -> GeneratedReport:
    ensure(subject_of(user), Action.REPORT_RISK_REGISTER)
    content, details = risk_register_report.build(db, user)
    return _finish(db, user, "risk_register", f"rejestr-ryzyk-{_stamp()}.pdf", content, details)
