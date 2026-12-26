from dataclasses import asdict
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.audit import chain, checkpoints, findings, service
from app.audit.schemas import (
    AuditLogRead, AuditVerifyRead, CheckpointCheckRead, CheckpointRead, FindingClose, FindingCreate, FindingPlan,
    FindingRead, FindingReject, FindingReport,
)
from app.core.database import get_db
from app.identity.dependencies import CurrentUser, permit
from app.identity.models import User
from app.permissions import Action

# Tylko odczyt: brak POST/PATCH/DELETE, wpisy powstają wyłącznie jako skutek innych operacji.
router = APIRouter(prefix="/api/v1/audit-log", tags=["audit"])

Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[AuditLogRead])
def list_audit_log(
    user: Annotated[User, Depends(permit(Action.AUDIT_READ_OWN))],
    db: Db,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor_id: int | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Najnowsze wpisy jako pierwsze. Filtry łączą się warunkiem AND.

    Pełny dziennik widzi audytor; pracownik dostaje wyłącznie wpisy o własnych działaniach.
    """
    return service.list_entries(
        db, user, entity_type=entity_type, entity_id=entity_id, actor_id=actor_id, skip=skip, limit=limit,
    )


@router.get("/verify", response_model=AuditVerifyRead)
def verify_audit_log(
    user: Annotated[User, Depends(permit(Action.AUDIT_VERIFY))],
    db: Db,
    checkpoint_entry_id: Annotated[int | None, Query(ge=1)] = None,
    checkpoint_hash: Annotated[str | None, Query(pattern="^[0-9a-f]{64}$")] = None,
):
    """Przelicza łańcuch hashy od pierwszego wpisu (tylko audytor).

    Podaj zapisany wcześniej checkpoint (`checkpoint_entry_id` + `checkpoint_hash`), żeby wykryć także
    usunięcie ostatnich wpisów albo przepisanie łańcucha od nowa. Każda weryfikacja zostaje w dzienniku
    jako `integrity_verified` (dowód regularnego przeglądu).
    """
    if (checkpoint_entry_id is None) != (checkpoint_hash is None):
        raise HTTPException(status_code=422, detail="Checkpoint wymaga obu pól: checkpoint_entry_id i checkpoint_hash")
    checkpoint = chain.Checkpoint(checkpoint_entry_id, checkpoint_hash) if checkpoint_entry_id else None
    result, checks = service.verify_for(db, user, checkpoint)
    checkpoints_valid = all(c.ok for c in checks)
    chain_problem = None if result.valid else result.reason
    return AuditVerifyRead(
        **{**asdict(result), "valid": result.valid and checkpoints_valid},
        algorithm=chain.ALGORITHM, hash_version=chain.HASH_VERSION,
        last_hash_version=service.last_hash_version(db), verified_at=datetime.now(timezone.utc),
        chain_valid=result.valid, checkpoints_valid=checkpoints_valid,
        first_problem=chain_problem or next((c.problem for c in checks if not c.ok), None),
        checkpoints=[CheckpointCheckRead(**asdict(c), ok=c.ok) for c in checks],
    )


@router.get("/checkpoints", response_model=list[CheckpointRead])
def list_checkpoints(user: Annotated[User, Depends(permit(Action.AUDIT_CHECKPOINT_LIST))], db: Db):
    """Zapisane punkty kontrolne łańcucha (najnowsze pierwsze), ze statusem znacznika czasu TSA. Tylko audytor."""
    return checkpoints.list_for(db, user)


@router.get("/checkpoints/{checkpoint_id}/{kind}", response_class=Response, responses={
    200: {"content": {"application/json": {}, "application/timestamp-reply": {}}},
})
def download_checkpoint(
    checkpoint_id: int, kind: Literal["json", "tsr"],
    user: Annotated[User, Depends(permit(Action.AUDIT_CHECKPOINT_DOWNLOAD))], db: Db,
):
    """Treść punktu (.json) albo odpowiedź TSA (.tsr) do niezależnej weryfikacji, np.
    `openssl ts -verify -data checkpoint.json -in checkpoint.tsr -CAfile tsa-ca.pem`."""
    content, media_type, filename = checkpoints.download(db, user, checkpoint_id, kind)
    return Response(content, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store",
    })


# ───────────────────────────── Ustalenia audytowe ─────────────────────────────
# Brak DELETE: ustalenie zostaje w rejestrze; kończy się zamknięciem przez innego audytora.
findings_router = APIRouter(prefix="/api/v1/findings", tags=["findings"])


@findings_router.get("", response_model=list[FindingRead])
def list_findings(user: Annotated[User, Depends(permit(Action.FINDING_LIST))], db: Db):
    """Audytor, RM i zarząd widzą wszystkie ustalenia; pracownik – te, za których działania odpowiada."""
    return [findings.present(db, f, user) for f in findings.list_findings(db, user)]


@findings_router.post("", response_model=FindingRead, status_code=status.HTTP_201_CREATED)
def create_finding(payload: FindingCreate, user: Annotated[User, Depends(permit(Action.FINDING_CREATE))], db: Db):
    """Nowe ustalenie (audytor), opcjonalnie powiązane z aktywem, ryzykiem i kontrolą Annex A."""
    return findings.present(db, findings.create(db, user, payload), user)


@findings_router.get("/{finding_id}", response_model=FindingRead)
def get_finding(finding_id: int, user: CurrentUser, db: Db):
    return findings.present(db, findings.get_finding(db, user, finding_id), user)


@findings_router.post("/{finding_id}/action", response_model=FindingRead)
def plan_finding(finding_id: int, payload: FindingPlan, user: Annotated[User, Depends(permit(Action.FINDING_PLAN))],
                 db: Db):
    """Działanie korygujące, odpowiedzialny i termin (Risk Manager); można je zmienić przed wykonaniem."""
    return findings.present(db, findings.plan(db, user, finding_id, payload), user)


@findings_router.post("/{finding_id}/done", response_model=FindingRead)
def report_finding(finding_id: int, payload: FindingReport,
                   user: Annotated[User, Depends(permit(Action.FINDING_REPORT))], db: Db):
    """Zgłoszenie wykonania działania przez odpowiedzialnego (albo jego zastępcę) lub Risk Managera."""
    return findings.present(db, findings.report(db, user, finding_id, payload), user)


@findings_router.post("/{finding_id}/close", response_model=FindingRead)
def close_finding(finding_id: int, payload: FindingClose, user: Annotated[User, Depends(permit(Action.FINDING_CLOSE))],
                  db: Db):
    """Zamknięcie przez audytora innego niż zgłaszający – bez wyjątku."""
    return findings.present(db, findings.close(db, user, finding_id, payload), user)


@findings_router.post("/{finding_id}/reject", response_model=FindingRead)
def reject_finding(finding_id: int, payload: FindingReject,
                   user: Annotated[User, Depends(permit(Action.FINDING_REJECT))], db: Db):
    """Odrzucenie wykonania z uzasadnieniem (audytor inny niż zgłaszający); działanie wraca do odpowiedzialnego."""
    return findings.present(db, findings.reject(db, user, finding_id, payload), user)
