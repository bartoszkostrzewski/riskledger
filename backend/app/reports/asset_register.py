"""Raport „Rejestr aktywów” (ISO 27001 A.5.9): ewidencja aktywów z oceną CIA, krytycznością i ryzykami.

Dane pochodzą z tych samych funkcji co API (widoczność pytającego, krytyczność z dziedziczeniem od aktywów
podstawowych), więc raport i eksport CSV pokazują to samo, co ekran ewidencji.
"""
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.assets import service as assets
from app.assets.schemas import AssetRead
from app.identity.models import User
from app.reports import labels
from app.reports.csv_export import to_csv
from app.reports.pdf import ReportMeta, render_pdf
from app.risks import scoring
from app.risks import service as risks
from app.risks import settings as risk_settings
from app.risks.models import RiskStatus

TITLE = "Rejestr aktywów"
ASSET_TYPE = {"information": "Informacja", "software": "Oprogramowanie", "hardware": "Sprzęt", "service": "Usługa",
              "people": "Ludzie", "facility": "Obiekt"}
CLASSIFICATION = {"public": "Publiczne", "internal": "Wewnętrzne", "confidential": "Poufne", "secret": "Tajne"}
LEVEL_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}


@dataclass(frozen=True)
class AssetRow:
    asset: AssetRead
    owner_name: str | None
    open_risks: int
    highest_level: str | None      # najwyższy poziom wśród ocenionych otwartych ryzyk


def collect(db: Session, user: User) -> list[AssetRow]:
    """Aktywa w ewidencji (bez archiwum), od najbardziej krytycznych, z liczbą i najwyższym poziomem ryzyk."""
    found = assets.list_assets(db, user, include_archived=False)
    presented = assets.present_many(db, found, user)
    owners = {a.id: a.owner.full_name if a.owner else None for a in found}
    thresholds = risk_settings.current(db).thresholds
    open_risks: dict[int, list[str | None]] = {}
    for r in risks.list_risks(db, user, asset_id=None, threat_id=None, status=None, level=None, risk_owner_id=None):
        if r.status != RiskStatus.CLOSED:
            level = scoring.risk_level(r.score, thresholds) if r.score is not None else None
            open_risks.setdefault(r.asset_id, []).append(level)
    rows = []
    for a in presented:
        levels = [lv for lv in open_risks.get(a.id, []) if lv is not None]
        rows.append(AssetRow(a, owners[a.id], len(open_risks.get(a.id, [])),
                             max(levels, key=LEVEL_RANK.__getitem__) if levels else None))
    return sorted(rows, key=lambda row: (-row.asset.criticality, row.asset.name.casefold(), row.asset.id))


def _details(rows: list[AssetRow]) -> dict:
    return {"assets": len(rows), "risks": sum(row.open_risks for row in rows)}


def build_pdf(db: Session, user: User) -> tuple[bytes, dict]:
    rows = collect(db, user)
    meta = ReportMeta(title=TITLE, author=f"{user.full_name} ({labels.label(labels.ROLE, user.role)})",
                      generated_at=datetime.now(timezone.utc))
    pdf = render_pdf("asset_register.html", meta, labels=labels, label=labels.label, key=labels.key, rows=rows,
                     asset_type=ASSET_TYPE, classification_label=CLASSIFICATION)
    return pdf, _details(rows)


CSV_HEADER = (
    "ID", "Nazwa", "Typ", "Klasyfikacja", "Lokalizacja", "Właściciel",
    "Poufność", "Integralność", "Dostępność", "Poufność efektywna", "Integralność efektywna", "Dostępność efektywna",
    "Krytyczność", "Krytyczność dziedziczona", "Wspiera aktywa", "Otwarte ryzyka", "Najwyższy poziom ryzyka",
)


def build_csv(db: Session, user: User) -> tuple[bytes, dict]:
    rows = collect(db, user)
    content = to_csv(CSV_HEADER, (
        (a.id, a.name, ASSET_TYPE[a.asset_type.value], CLASSIFICATION[a.classification.value], a.location,
         row.owner_name, a.confidentiality, a.integrity, a.availability, a.effective_confidentiality,
         a.effective_integrity, a.effective_availability, a.criticality, a.criticality_inherited,
         ", ".join(s.name for s in a.supports), row.open_risks,
         labels.LEVEL[row.highest_level] if row.highest_level else None)
        for row in rows for a in [row.asset]
    ))
    return content, _details(rows)
