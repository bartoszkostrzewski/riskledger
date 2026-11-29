"""Raport „Deklaracja stosowania” (ISO/IEC 27001 6.1.3 d): 93 kontrole Annex A z uzasadnieniem i ryzykami.

Domyślnie obowiązująca (zatwierdzona) wersja. Wersja robocza albo oczekująca jest wyraźnie oznaczona
jako projekt, żeby nie dało się jej pomylić z dokumentem zatwierdzonym przez zarząd.
"""
from datetime import datetime, timezone
from itertools import groupby

from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.identity.models import User
from app.reports import labels
from app.reports.pdf import ReportMeta, render_pdf
from app.soa import service as soa
from app.soa.models import SoaStatus

TITLE = "Deklaracja stosowania"


def build(db: Session, user: User, version_id: int | None) -> tuple[bytes, dict]:
    if version_id is None:
        version = soa.current(db)
        if version is None:
            raise NotFound("Nie ma jeszcze zatwierdzonej deklaracji stosowania – wskaż wersję (version_id)")
    else:
        version = soa.get_version(db, user, version_id)
    detail = soa.present_detail(db, version, user)
    themes = [(labels.label(labels.ANNEX_A_THEME, theme), list(entries))
              for theme, entries in groupby(detail.entries, key=lambda e: e.theme)]
    approved = version.status == SoaStatus.APPROVED
    meta = ReportMeta(
        title=f"{TITLE} – wersja {version.version}" if approved else f"{TITLE} – PROJEKT",
        author=f"{user.full_name} ({labels.label(labels.ROLE, user.role)})",
        generated_at=datetime.now(timezone.utc),
    )
    pdf = render_pdf("soa.html", meta, labels=labels, label=labels.label, key=labels.key, soa=detail,
                     approved=approved, themes=themes)
    return pdf, {"soa_version_id": version.id, "soa_version": version.version, "soa_status": version.status.value}
