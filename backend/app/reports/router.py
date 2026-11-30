"""Raporty PDF i eksporty CSV do pobrania. Router tylko spina HTTP: dane i uprawnienia są w modułach raportów."""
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
CSV = {200: {"content": {"text/csv": {}}, "description": "Plik CSV (UTF-8 z BOM, separator średnik – pod Excela)"}}


def _pdf(report: service.GeneratedReport) -> Response:
    return _file(report, "application/pdf")


def _csv(report: service.GeneratedReport) -> Response:
    return _file(report, "text/csv; charset=utf-8")


def _file(report: service.GeneratedReport, media_type: str) -> Response:
    # attachment: przeglądarka zapisuje plik zamiast otwierać go w karcie; no-store: raport jest poufny.
    return Response(report.content, media_type=media_type, headers={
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


@router.get("/risk-register.csv", response_class=Response, responses=CSV)
def risk_register_csv(user: Annotated[User, Depends(permit(Action.REPORT_RISK_REGISTER))], db: Db):
    """Rejestr ryzyk w CSV (jeden wiersz na ryzyko) do dalszej analizy w arkuszu. Te same dane i ten sam
    wpis w audit logu (z hashem pliku) co raport PDF. Wartości mogące być formułą arkusza są zneutralizowane.
    """
    return _csv(service.risk_register_csv(db, user))


@router.get("/asset-register.pdf", response_class=Response, responses=PDF)
def asset_register(user: Annotated[User, Depends(permit(Action.REPORT_ASSET_REGISTER))], db: Db):
    """Rejestr aktywów: aktywa w ewidencji z ocenami CIA (własnymi i efektywnymi), krytycznością,
    zależnościami i liczbą otwartych ryzyk. Generowanie zostaje w audit logu z hashem pliku.
    """
    return _pdf(service.asset_register(db, user))


@router.get("/asset-register.csv", response_class=Response, responses=CSV)
def asset_register_csv(user: Annotated[User, Depends(permit(Action.REPORT_ASSET_REGISTER))], db: Db):
    """Rejestr aktywów w CSV (jeden wiersz na aktywo), z tym samym wpisem w audit logu co PDF."""
    return _csv(service.asset_register_csv(db, user))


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
