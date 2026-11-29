"""Raporty PDF do pobrania. Router tylko spina HTTP: dane i uprawnienia są w modułach raportów."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.identity.dependencies import permit
from app.identity.models import User
from app.permissions import Action
from app.reports import service

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])

Db = Annotated[Session, Depends(get_db)]
PDF = {200: {"content": {"application/pdf": {}}, "description": "Plik PDF"}}


def _pdf(report: service.GeneratedReport) -> Response:
    # attachment: przeglądarka zapisuje plik zamiast otwierać go w karcie; no-store: raport jest poufny.
    return Response(report.content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{report.filename}"',
        "Cache-Control": "no-store",
        "X-Content-SHA256": report.sha256,
    })


@router.get("/risk-register.pdf", response_class=Response, responses=PDF)
def risk_register(user: Annotated[User, Depends(permit(Action.REPORT_RISK_REGISTER))], db: Db):
    """Rejestr ryzyk: podsumowanie, macierze 5×5, ryzyka ponad apetytem, rejestr i plany.

    Zawiera to, co pytający widzi w aplikacji. Raport audytora ma też punkt kontrolny audit logu.
    Każde wygenerowanie zostaje w dzienniku jako `report_generated` z hashem SHA-256 pliku
    (ten sam hash jest w nagłówku `X-Content-SHA256`).
    """
    return _pdf(service.risk_register(db, user))


@router.get("/soa.pdf", response_class=Response, responses=PDF)
def soa(
    user: Annotated[User, Depends(permit(Action.REPORT_SOA))],
    db: Db,
    version_id: Annotated[int | None, Query(description="Wersja deklaracji; domyślnie obowiązująca")] = None,
):
    """Deklaracja stosowania: 93 kontrole Annex A, uzasadnienia, stan wdrożenia i powiązane ryzyka.

    Wersja niezatwierdzona jest oznaczona jako projekt. Generowanie zostaje w audit logu z hashem pliku.
    """
    return _pdf(service.soa(db, user, version_id))
