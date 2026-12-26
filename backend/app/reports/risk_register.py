"""Raport „Rejestr ryzyk” (ISO 27001 6.1.2, 8.2): podsumowanie, macierze, ryzyka ponad apetytem, rejestr, plany.

Dane pochodzą z tych samych funkcji co API, więc raport pokazuje dokładnie to, co pytający widzi w aplikacji.
Raport audytora zawiera dodatkowo punkt kontrolny audit logu (stan łańcucha hashy w chwili generowania).
"""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.audit import service as audit
from app.audit.models import AuditCheckpoint, CheckpointStatus
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action
from app.reports import labels
from app.reports.csv_export import to_csv
from app.reports.pdf import ReportMeta, render_pdf
from app.reports.svg import Cell, risk_matrix_svg
from app.risks import dashboard, plans
from app.risks import service as risks
from app.risks import settings as risk_settings
from app.risks.models import RiskStatus
from app.risks.schemas import MatrixRead, RiskRead

TITLE = "Rejestr ryzyk"


def _matrix_svg(matrix: MatrixRead, title: str) -> str:
    return risk_matrix_svg([Cell(**c.model_dump()) for c in matrix.cells], title)


def _by_severity(items: list[RiskRead]) -> list[RiskRead]:
    """Od najwyższego wyniku; nieocenione na końcu (w rejestrze są osobno oznaczone)."""
    return sorted(items, key=lambda r: (r.score is None, -(r.score or 0), r.asset_name.casefold(), r.id))


def build(db: Session, user: User) -> tuple[bytes, dict]:
    """PDF i dane do wpisu w audit logu (co znalazło się w raporcie)."""
    permissions_subject = subject_of(user)
    generated_at = datetime.now(timezone.utc)
    cfg = risk_settings.current(db)
    summary = dashboard.summary(db, user)
    inherent = dashboard.matrix(db, user, "inherent")
    residual = dashboard.matrix(db, user, "residual")

    register = _by_severity(risks.present_many(
        db, risks.list_risks(db, user, asset_id=None, threat_id=None, status=None, level=None, risk_owner_id=None),
        user,
    ))
    open_risks = [r for r in register if r.status != RiskStatus.CLOSED]
    above = [r for r in open_risks if r.above_appetite]
    tasks = sorted(
        plans.present_many(db, plans.list_plans(db, user, risk_id=None, responsible_id=None, status=None,
                                                overdue=None), user),
        key=lambda p: (p.due_date is None, p.due_date or generated_at.date(), p.id),
    )

    checkpoint = timestamped = None
    if permissions.authorize(permissions_subject, Action.AUDIT_VERIFY):
        # Bez wpisu „integrity_verified”: wpisem z tego raportu jest „report_generated” zapisany po wygenerowaniu.
        checkpoint = audit.verify_chain(db)
        # Ostatni punkt kontrolny potwierdzony przez zewnętrzny TSA (RFC 3161).
        timestamped = db.scalar(select(AuditCheckpoint).where(AuditCheckpoint.status == CheckpointStatus.TIMESTAMPED)
                                .order_by(AuditCheckpoint.id.desc()).limit(1))

    meta = ReportMeta(title=TITLE, author=f"{user.full_name} ({labels.label(labels.ROLE, user.role)})",
                      generated_at=generated_at)
    pdf = render_pdf(
        "risk_register.html", meta, labels=labels, label=labels.label, key=labels.key, settings=cfg, summary=summary,
        inherent_svg=_matrix_svg(inherent, "Macierz ryzyka nieodłącznego"),
        residual_svg=_matrix_svg(residual, "Macierz ryzyka szczątkowego"),
        not_assessed=(inherent.not_assessed, residual.not_assessed),
        register=register, open_count=len(open_risks), above=above, plans=tasks, checkpoint=checkpoint,
        timestamped=timestamped,
    )
    details = {
        "risks": len(register), "plans": len(tasks), "settings_version": cfg.version,
        "audit_checkpoint_entry_id": checkpoint.last_entry_id if checkpoint else None,
        "audit_checkpoint_hash": checkpoint.chain_hash if checkpoint else None,
        "audit_timestamped_checkpoint_id": timestamped.id if timestamped else None,
    }
    return pdf, details


CSV_HEADER = (
    "ID", "Aktywo", "Kod zagrożenia", "Zagrożenie", "Scenariusz", "Podatność",
    "P", "S", "Wynik", "Poziom", "Ponad apetytem", "P szczątkowe", "S szczątkowy", "Wynik szczątkowy",
    "Poziom szczątkowy", "Strategia", "Status", "Właściciel ryzyka", "Ostatnia ocena", "Następny przegląd",
    "Akceptacja", "Akceptacja ważna do",
)


def build_csv(db: Session, user: User) -> tuple[bytes, dict]:
    """Rejestr w CSV: te same ryzyka i ta sama kolejność co w raporcie PDF."""
    register = _by_severity(risks.present_many(
        db, risks.list_risks(db, user, asset_id=None, threat_id=None, status=None, level=None, risk_owner_id=None),
        user,
    ))
    content = to_csv(CSV_HEADER, (
        (r.id, r.asset_name, r.threat_code, r.threat_name, r.description, r.vulnerability,
         r.likelihood, r.impact, r.score, labels.label(labels.LEVEL, r.level) if r.level else None, r.above_appetite,
         r.residual_likelihood, r.residual_impact, r.residual_score,
         labels.label(labels.LEVEL, r.residual_level) if r.residual_level else None,
         labels.label(labels.TREATMENT, r.treatment) if r.treatment else None,
         labels.label(labels.RISK_STATUS, r.status), r.risk_owner_name, r.assessed_at, r.next_review_on,
         labels.label(labels.ACCEPTANCE_STATUS, r.acceptance_status) if r.acceptance_status else None,
         r.acceptance_valid_until)
        for r in register
    ))
    return content, {"risks": len(register), "settings_version": risk_settings.current(db).version}
