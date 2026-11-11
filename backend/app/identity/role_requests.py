"""Wnioski o role uprzywilejowane.

Zatwierdzenie to jedna transakcja: blokada wniosku i konta (SELECT ... FOR UPDATE), sprawdzenie stanu,
sprawdzenie odpowiedzialności, zmiana roli i wpisy w audit logu. Dwie równoczesne decyzje nie przejdą obie.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.errors import ensure
from app.core.errors import Conflict, NotFound, Unprocessable
from app.core.logging import log_event, security_logger
from app.identity.dependencies import subject_of
from app.identity.models import Role, RoleRequest, RoleRequestStatus, User
from app.identity.roles import MAX_RECOMMENDED_ADMINS, PRIVILEGED_ROLES, ROLE_LABEL, admin_limit_warning
from app.identity.schemas import RoleRequestApprove, RoleRequestCreate, RoleRequestRead, RoleRequestReject
from app.identity.service import ensure_responsibilities_allow, other_active_board_members
from app import permissions
from app.permissions import Action
from app.permissions.types import RoleRequestFacts

NOT_FOUND = "Nie znaleziono wniosku"


def active_admin_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.role == Role.ADMIN, User.is_active.is_(True)))


def present_all(db: Session, requests: list[RoleRequest], actor: User) -> list[RoleRequestRead]:
    """Wnioski z ostrzeżeniami oraz `can`/`my_relation` dla oglądającego (liczone na bieżąco, nie zapisywane)."""
    subject = subject_of(actor)
    admins = None
    other_board = other_active_board_members(db, actor.id)   # jedno zapytanie na całą listę
    result = []
    for request in requests:
        pending = request.status == RoleRequestStatus.PENDING
        warnings: list[str] = []
        if pending and request.requested_role == Role.ADMIN:
            admins = active_admin_count(db) if admins is None else admins
            if warning := admin_limit_warning(admins + 1):
                warnings.append(warning)
        # „Czy w ogóle mogę rozstrzygnąć”: liczymy z potwierdzonym wyjątkiem governance, bo przy jednoosobowym
        # zarządzie decyzja jest możliwa właśnie jako wyjątek. Sam zapis i tak sprawdza silnik ponownie.
        facts = RoleRequestFacts(target_id=request.user_id, requested_role=request.requested_role, pending=pending,
                                 other_board_members=other_board, governance_confirmed=True)
        can = {"decide": pending and permissions.authorize(subject, Action.ROLE_REQUEST_APPROVE, facts).allowed}
        relation = ["subject"] if request.user_id == actor.id else []
        result.append(RoleRequestRead.model_validate(request).model_copy(
            update={"warnings": warnings, "can": can, "my_relation": relation}))
    return result


def present(db: Session, request: RoleRequest, actor: User) -> RoleRequestRead:
    return present_all(db, [request], actor)[0]



def _facts(db: Session, request: RoleRequest, decider: User, governance_confirmed: bool) -> RoleRequestFacts:
    return RoleRequestFacts(
        target_id=request.user_id,
        requested_role=request.requested_role,
        pending=request.status == RoleRequestStatus.PENDING,
        other_board_members=other_active_board_members(db, decider.id),
        governance_confirmed=governance_confirmed,
    )


def list_requests(db: Session, actor: User, *, status: RoleRequestStatus | None) -> list[RoleRequest]:
    ensure(subject_of(actor), Action.ROLE_REQUEST_LIST)
    query = select(RoleRequest).order_by(RoleRequest.id.desc())
    if status is not None:
        query = query.where(RoleRequest.status == status)
    return db.scalars(query).all()


def create_request(db: Session, actor: User, payload: RoleRequestCreate) -> RoleRequest:
    target = db.get(User, payload.user_id)
    if target is None:
        raise NotFound("Nie znaleziono użytkownika")
    ensure(subject_of(actor), Action.ROLE_REQUEST_CREATE,
           RoleRequestFacts(target_id=target.id, requested_role=payload.role))
    if payload.role not in PRIVILEGED_ROLES:
        raise Unprocessable(f"Rolę „{ROLE_LABEL[payload.role]}” administrator nadaje bezpośrednio, bez wniosku")
    if not target.is_active:
        raise Conflict("Konto jest nieaktywne. Aktywuj je przed złożeniem wniosku")
    if target.role == payload.role:
        raise Conflict(f"Ta osoba ma już rolę „{ROLE_LABEL[payload.role]}”")
    pending = db.scalar(select(RoleRequest.id).where(
        RoleRequest.user_id == target.id, RoleRequest.status == RoleRequestStatus.PENDING))
    if pending is not None:
        raise Conflict(f"Dla tej osoby czeka już wniosek #{pending}")

    request = RoleRequest(
        user_id=target.id,
        requested_role=payload.role,
        previous_role=target.role,
        justification=payload.justification,
        requested_by_id=actor.id,
        status=RoleRequestStatus.PENDING,
    )
    db.add(request)
    audit.record(db, actor=actor, action=AuditAction.CREATE, entity=request)
    db.commit()
    db.refresh(request)
    return request


def _lock_pending(db: Session, request_id: int) -> RoleRequest:
    # FOR UPDATE: druga, równoległa decyzja czeka na koniec pierwszej i zobaczy już rozpatrzony wniosek.
    request = db.scalar(select(RoleRequest).where(RoleRequest.id == request_id).with_for_update())
    if request is None:
        raise NotFound(NOT_FOUND)
    if request.status != RoleRequestStatus.PENDING:
        raise Conflict("Wniosek został już rozpatrzony")
    return request


def _decide(request: RoleRequest, decider: User, status: RoleRequestStatus, note: str | None, exception: bool) -> None:
    request.status = status
    request.decided_by_id = decider.id
    request.decided_at = datetime.now(timezone.utc)
    request.decision_note = note
    request.governance_exception = exception


def approve(db: Session, actor: User, request_id: int, payload: RoleRequestApprove) -> RoleRequest:
    try:
        request = _lock_pending(db, request_id)
        decision = ensure(subject_of(actor), Action.ROLE_REQUEST_APPROVE,
                          _facts(db, request, actor, payload.governance_exception))
        exception = decision.exception is not None
        if exception and not (payload.note and payload.note.strip()):
            raise Unprocessable("Wyjątek governance wymaga uzasadnienia w polu note")

        target = db.scalar(select(User).where(User.id == request.user_id).with_for_update())
        if not target.is_active:
            raise Conflict("Konto jest nieaktywne. Wniosek można tylko odrzucić")
        # Sprawdzenie odpowiedzialności w tej samej transakcji co zmiana roli.
        ensure_responsibilities_allow(db, target, new_role=request.requested_role, deactivate=False)

        request_before, user_before = audit.snapshot(request), audit.snapshot(target)
        target.role = request.requested_role
        _decide(request, actor, RoleRequestStatus.APPROVED, payload.note, exception)
        audit.record(db, actor=actor, action=AuditAction.APPROVE, entity=request, before=request_before)
        audit.record(db, actor=actor, action=AuditAction.UPDATE, entity=target, before=user_before)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(request)
    if request.requested_role == Role.ADMIN and (admins := active_admin_count(db)) > MAX_RECOMMENDED_ADMINS:
        # Tylko identyfikatory, bez danych osobowych – to log techniczny, nie audit log.
        log_event(security_logger, logging.WARNING, "admin_limit_exceeded",
                  active_admins=admins, role_request_id=request.id)
    return request


def reject(db: Session, actor: User, request_id: int, payload: RoleRequestReject) -> RoleRequest:
    try:
        request = _lock_pending(db, request_id)
        decision = ensure(subject_of(actor), Action.ROLE_REQUEST_REJECT,
                          _facts(db, request, actor, payload.governance_exception))
        before = audit.snapshot(request)
        _decide(request, actor, RoleRequestStatus.REJECTED, payload.note, decision.exception is not None)
        audit.record(db, actor=actor, action=AuditAction.REJECT, entity=request, before=before)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(request)
    return request
