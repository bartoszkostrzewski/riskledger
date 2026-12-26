"""Operacje na kontach użytkowników (transakcyjne, z wpisem w audit logu)."""
import logging
import secrets
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.config import settings
from app.core.errors import ensure
from app.core.logging import log_event, security_logger
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound, Unprocessable
from app.identity import lockout, security
from app.identity.dependencies import subject_of
from app.identity.models import Role, User
from app.identity.roles import ROLE_LABEL
from app import permissions
from app.identity.schemas import MeRead, PasswordChange, UserCreate, UserDirectoryEntry, UserRead, UserUpdate
from app.permissions import Action, DelegationFacts, RoleGrantFacts, RoleRequestFacts, UserFacts
from app.permissions.responsibilities import RESPONSIBILITY_LABEL, Responsibility, can_hold
# Odpowiedzialności to relacje z obiektami innych modułów; czytamy tylko ich modele, nie routery.
from app.assets.models import Asset
from app.risks.models import MitigationPlan, PlanStatus, Risk, RiskStatus

NOT_FOUND = "Nie znaleziono użytkownika"


def facts_of(user: User) -> UserFacts:
    return UserFacts(id=user.id, role=user.role, is_active=user.is_active)


def _get(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound(NOT_FOUND)
    return user


def _lockout_policy() -> lockout.LockoutPolicy:
    return lockout.LockoutPolicy(settings.login_max_failed_attempts, settings.login_lockout_minutes)


def _lockout_state(user: User) -> lockout.LockoutState:
    locked_until = user.locked_until
    if locked_until is not None and locked_until.tzinfo is None:
        # SQLite (testy) zwraca daty bez strefy; w bazie zapisujemy zawsze UTC.
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    return lockout.LockoutState(user.failed_login_attempts, locked_until)


def authenticate(db: Session, email: str, password: str, *, now: datetime | None = None) -> User | None:
    """Zwraca konto przy udanym logowaniu, w każdym innym przypadku None – bez zdradzania przyczyny.

    Zły e-mail, złe hasło, konto nieaktywne i zablokowane dają ten sam wynik i ten sam czas odpowiedzi.
    """
    now = now or datetime.now(timezone.utc)
    # FOR UPDATE: równoległe nieudane próby nie nadpisują sobie licznika.
    user = db.scalar(select(User).where(User.email == email.strip().lower()).with_for_update())
    # Hasło sprawdzamy zawsze (także dla nieznanego i zablokowanego konta), żeby czas odpowiedzi był taki sam.
    password_ok = security.verify_password(password, user.hashed_password if user else None)
    if user is None:
        return None   # nieznany e-mail: nic nie zapisujemy, żeby nie tworzyć śladów nieistniejących kont

    state = _lockout_state(user)
    if lockout.is_locked(state, now):
        db.rollback()   # zwalnia blokadę wiersza; stan bez zmian, próba nie przedłuża blokady
        # Do audit logu nie trafia (nic się nie zmienia), ale admin powinien widzieć trwający atak.
        log_event(security_logger, logging.WARNING, "login_during_lock", user_id=user.id)
        return None

    success = password_ok and user.is_active
    new_state = lockout.after_success() if success else lockout.after_failure(state, now, _lockout_policy())
    user.failed_login_attempts = new_state.failed_attempts
    user.locked_until = new_state.locked_until
    _record_login(db, user, success, state, new_state)
    db.commit()
    return user if success else None


# Autor nieudanej próby jest nieznany (ktoś podał e-mail tego konta), więc nie przypisujemy jej właścicielowi.
UNAUTHENTICATED_ACTOR = "unauthenticated"


def _record_login(db: Session, user: User, success: bool,
                  before: lockout.LockoutState, after: lockout.LockoutState) -> None:
    """Zdarzenia logowania w audit logu (ISO 27001 A.8.15). Hasła i wpisanego e-maila nie zapisujemy."""
    if success:
        audit.record(db, actor=user, action=AuditAction.LOGIN, entity=user, changes={})
        return
    if after.locked_until is not None and before.locked_until != after.locked_until:
        changes = {"locked_until": {"old": None, "new": after.locked_until.isoformat()}}
        action = AuditAction.ACCOUNT_LOCKED
        log_event(security_logger, logging.WARNING, "account_locked", user_id=user.id,
                  locked_until=after.locked_until.isoformat())
    else:
        changes = {"failed_login_attempts": {"old": before.failed_attempts, "new": after.failed_attempts}}
        action = AuditAction.LOGIN_FAILED
    audit.record(db, actor=None, action=action, entity=user, changes=changes, actor_label=UNAUTHENTICATED_ACTOR)


def list_users(db: Session, actor: User) -> list[User]:
    ensure(subject_of(actor), Action.USER_LIST)
    return db.scalars(select(User).order_by(User.id)).all()


def get_user(db: Session, actor: User, user_id: int) -> User:
    user = _get(db, user_id)
    ensure(subject_of(actor), Action.USER_READ, facts_of(user), not_found=NOT_FOUND)
    return user


def create_user(db: Session, actor: User, payload: UserCreate) -> User:
    ensure(subject_of(actor), Action.USER_CREATE)
    ensure(subject_of(actor), Action.USER_GRANT_ROLE, RoleGrantFacts(target_id=None, role=payload.role))
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise Conflict("Użytkownik o tym adresie e-mail już istnieje", field="email")
    oidc_mode = settings.auth_mode == "oidc"
    if oidc_mode and payload.password is not None:
        raise Unprocessable("Hasłami zarządza Keycloak (AUTH_MODE=oidc) – ustaw je albo zresetuj w konsoli Keycloaka", field="password")
    if not oidc_mode and payload.password is None:
        raise Unprocessable("Podaj hasło startowe", field="password")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        # Przy Keycloaku hasło w aplikacji nie istnieje: zapisujemy hash losowego sekretu, którego nikt nie zna.
        hashed_password=security.hash_password(payload.password or secrets.token_urlsafe(32)),
        must_change_password=not oidc_mode,   # hasło startowe zna administrator
    )
    db.add(user)
    audit.record(db, actor=actor, action=AuditAction.CREATE, entity=user)
    db.commit()
    db.refresh(user)
    return user


def list_directory(db: Session, actor: User) -> list[UserDirectoryEntry]:
    subject = subject_of(actor)
    ensure(subject, Action.USER_DIRECTORY)
    # E-mail jako unikalny klucz widzi tylko ten, kto przekazuje odpowiedzialności (wyznacza właścicieli albo
    # zastępcę) – imiona się powtarzają, a pomyłka oznacza przekazanie zadań obcej osobie. Reszta: same nazwiska.
    show_email = any(permissions.authorize(subject, action)
                     for action in (Action.ASSET_CHANGE_OWNER, Action.RISK_ASSIGN_OWNER, Action.DELEGATION_CREATE))
    return [
        UserDirectoryEntry(id=u.id, full_name=u.full_name, role=u.role, is_active=u.is_active,
                           email=u.email if show_email else None)
        for u in db.scalars(select(User).order_by(User.full_name, User.id)).all()
    ]


def responsibilities_of(db: Session, user_id: int) -> dict[Responsibility, list[dict]]:
    """Aktywne odpowiedzialności osoby: aktywa w ewidencji, otwarte ryzyka, niezakończone zadania."""
    assets = db.scalars(
        select(Asset).where(Asset.owner_id == user_id, Asset.archived_at.is_(None)).order_by(Asset.id)
    ).all()
    risks = db.scalars(
        select(Risk).where(Risk.risk_owner_id == user_id, Risk.status != RiskStatus.CLOSED).order_by(Risk.id)
    ).all()
    plans = db.scalars(
        select(MitigationPlan)
        .where(MitigationPlan.responsible_id == user_id,
               MitigationPlan.status.not_in([PlanStatus.VERIFIED, PlanStatus.CANCELLED]))
        .order_by(MitigationPlan.id)
    ).all()
    return {
        Responsibility.ASSET_OWNER: [{"type": "asset", "id": a.id, "name": a.name} for a in assets],
        Responsibility.RISK_OWNER: [{"type": "risk", "id": r.id, "name": f"Ryzyko #{r.id}"} for r in risks],
        Responsibility.ASSIGNEE: [{"type": "plan", "id": p.id, "name": p.title} for p in plans],
    }


def ensure_responsibilities_allow(db: Session, user: User, *, new_role: Role, deactivate: bool) -> None:
    """Konto z odpowiedzialnościami, których po zmianie nie mogłoby pełnić → 409 z listą.

    System niczego nie przepisuje sam: decyzję o nowym właścicielu podejmuje Risk Manager.
    """
    held = responsibilities_of(db, user.id)
    blocking = [
        {**item, "responsibility": resp.value}
        for resp, items in held.items()
        if deactivate or not can_hold(new_role, resp)
        for item in items
    ]
    if not blocking:
        return
    reason = "dezaktywować konta" if deactivate else f"nadać roli „{ROLE_LABEL[new_role]}”"
    labels = ", ".join(sorted({RESPONSIBILITY_LABEL[Responsibility(b["responsibility"])] for b in blocking}))
    raise Conflict(
        f"Nie można {reason}: osoba ma odpowiedzialności ({labels}), które trzeba najpierw przepisać "
        f"(robi to Risk Manager)",
        conflicts=blocking,
    )


def other_active_board_members(db: Session, user_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(User)
        .where(User.role == Role.BOARD, User.is_active.is_(True), User.id != user_id)
    )


def ensure_board_remains(db: Session, user: User) -> None:
    """Nie zostawiamy organizacji bez zarządu: tylko on zatwierdza role uprzywilejowane.

    Bez tej blokady admin mógłby jedną zmianą sprawić, że żadnego wniosku nie da się już rozpatrzyć.
    """
    if user.role == Role.BOARD and user.is_active and other_active_board_members(db, user.id) == 0:
        raise Conflict(
            "To jedyny aktywny członek zarządu. Bez zarządu nikt nie zatwierdzi wniosków o role. "
            "Najpierw nadaj rolę Zarząd innej osobie (wniosek), potem zmień to konto"
        )


def update_user(db: Session, actor: User, user_id: int, payload: UserUpdate) -> User:
    user = _get(db, user_id)
    ensure(subject_of(actor), Action.USER_UPDATE, facts_of(user))
    before = audit.snapshot(user)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)

    # Chroni przed zablokowaniem systemu: admin nie może sam sobie odebrać dostępu.
    if user.id == actor.id and (changes.get("is_active") is False or changes.get("role", Role.ADMIN) != Role.ADMIN):
        raise BadRequest("Nie możesz dezaktywować swojego konta ani odebrać sobie roli admin")

    role_changes = "role" in changes and changes["role"] != user.role
    if role_changes:
        ensure(subject_of(actor), Action.USER_GRANT_ROLE, RoleGrantFacts(target_id=user.id, role=changes["role"]))
    if changes.get("is_active") is True and not user.is_active:
        # Aktywacja przywraca rolę, którą konto będzie miało po zmianie: uprzywilejowana → tylko przez wniosek.
        ensure(subject_of(actor), Action.USER_GRANT_ROLE,
               RoleGrantFacts(target_id=user.id, role=changes.get("role", user.role), reactivation=True))
    deactivates = changes.get("is_active") is False and user.is_active
    if role_changes or deactivates:
        ensure_responsibilities_allow(db, user, new_role=changes.get("role", user.role), deactivate=deactivates)
        ensure_board_remains(db, user)

    if "password" in changes and settings.auth_mode == "oidc":
        raise Conflict("Hasłami zarządza Keycloak (AUTH_MODE=oidc) – ustaw je albo zresetuj w konsoli Keycloaka", field="password")
    if "password" in changes:
        user.hashed_password = security.hash_password(changes.pop("password"))
        # Nowe hasło to także sposób na odblokowanie konta po serii nieudanych logowań.
        user.failed_login_attempts, user.locked_until = 0, None
        # Reset cudzego hasła: nowe hasło zna admin, więc właściciel konta musi je zmienić.
        # Własne hasło admin zna sam, więc nie blokujemy go po jego zmianie.
        if user.id != actor.id:
            user.must_change_password = True
    for field, value in changes.items():
        setattr(user, field, value)
    audit.record(db, actor=actor, action=AuditAction.UPDATE, entity=user, before=before)
    db.commit()
    db.refresh(user)
    return user


# ───────────────────────────── Logowanie przez Keycloak (OIDC) ─────────────────────────────
def user_for_oidc_claims(db: Session, claims: dict) -> User:
    """Konto aplikacji dla tokenu z Keycloaka.

    Najpierw po `sub` (konto już powiązane). Przy pierwszym logowaniu – po zweryfikowanym e-mailu konta,
    które założył administrator; wiązanie zostaje w audit logu. Konta same się nie tworzą: kto nie ma konta
    w aplikacji, nie wejdzie, nawet jeśli istnieje w Keycloaku.
    """
    sub = claims["sub"]
    user = db.scalar(select(User).where(User.external_id == sub))
    if user is not None:
        return user

    email = str(claims.get("email") or "").strip().lower()
    if not email or claims.get("email_verified") is not True:
        raise Forbidden("Adres e-mail w Keycloaku nie jest zweryfikowany – konta nie da się powiązać",
                        code="email_not_verified")
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None:
        raise Forbidden("Brak konta w RiskLedger dla tego logowania – poproś administratora o założenie konta",
                        code="account_not_provisioned")
    if user.external_id is not None:
        # Ten e-mail jest już powiązany z innym kontem Keycloaka (np. konto w Keycloaku założone od nowa).
        raise Forbidden("Konto RiskLedger jest powiązane z innym logowaniem – poproś administratora o wyjaśnienie",
                        code="account_linked_elsewhere")

    before = audit.snapshot(user)
    user.external_id = sub
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=user, before=before)
    try:
        db.commit()
    except IntegrityError:
        # Dwa pierwsze żądania naraz: drugie przegrywa na UNIQUE i bierze konto powiązane przez pierwsze.
        db.rollback()
        user = db.scalar(select(User).where(User.external_id == sub))
        if user is None:
            raise
    log_event(security_logger, logging.INFO, "oidc_account_linked", user_id=user.id)
    return user


def change_own_password(db: Session, user: User, payload: PasswordChange) -> None:
    """Zmiana własnego hasła przez właściciela konta; zdejmuje wymóg zmiany po resecie."""
    if settings.auth_mode == "oidc":
        raise Conflict("Hasłami zarządza Keycloak (AUTH_MODE=oidc) – ustaw je albo zresetuj w konsoli Keycloaka")
    if not security.verify_password(payload.current_password, user.hashed_password):
        raise BadRequest("Obecne hasło jest nieprawidłowe", field="current_password")
    if payload.new_password == payload.current_password:
        raise Unprocessable("Nowe hasło musi różnić się od obecnego", field="new_password")

    before = audit.snapshot(user)
    user.hashed_password = security.hash_password(payload.new_password)
    user.must_change_password = False
    # W logu hash jest maskowany (audit/diff.py), widać tylko fakt zmiany hasła i zdjęcie flagi.
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=user, before=before)
    db.commit()


def credentials_in_keycloak() -> bool:
    """Hasła i TOTP w Keycloaku (AUTH_MODE=oidc). Funkcja, żeby testy (zawsze w trybie local) mogły ją podmienić."""
    return settings.auth_mode == "oidc"


def present(target: User, actor: User) -> UserRead:
    """Konto z polami `can` i `my_relation`: frontend włącza przyciski według nich, a nie według własnych warunków."""
    subject = subject_of(actor)
    is_self = target.id == actor.id
    edit = permissions.authorize(subject, Action.USER_UPDATE, facts_of(target)).allowed
    can = {
        "edit": edit,
        # Własnej roli i aktywności admin nie zmienia (ochrona przed odcięciem dostępu, patrz update_user).
        "change_role": edit and not is_self,
        "change_active": edit and not is_self,
        # Własne hasło zmienia się przez /auth/change-password, z podaniem obecnego.
        "reset_password": edit and not is_self and target.is_active and settings.auth_mode == "local",
        # W trybie Keycloaka: hasło tymczasowe losuje backend (admin nie wpisuje go sam).
        "reset_keycloak_password": permissions.authorize(subject, Action.USER_RESET_CREDENTIALS, facts_of(target)).allowed
        and not is_self and target.is_active and credentials_in_keycloak(),
        "request_role": permissions.authorize(
            subject, Action.ROLE_REQUEST_CREATE, RoleRequestFacts(target_id=target.id, requested_role=target.role),
        ).allowed and target.is_active,
    }
    relation = ["self"] if is_self else []
    return UserRead.model_validate(target).model_copy(update={"can": can, "my_relation": relation})


def present_me(user: User) -> MeRead:
    """Własne konto z `abilities`: operacje dostępne bez wskazania konkretnego obiektu."""
    subject = subject_of(user)

    def ok(action: Action) -> bool:
        return permissions.authorize(subject, action).allowed

    abilities = {
        "list_assets": ok(Action.ASSET_LIST),
        "create_asset": ok(Action.ASSET_CREATE),
        "assign_asset_owner": ok(Action.ASSET_CHANGE_OWNER),
        "view_archived_assets": ok(Action.ASSET_LIST_ARCHIVED),
        "list_threats": ok(Action.THREAT_LIST),
        "create_threat": ok(Action.THREAT_CREATE),
        "view_archived_threats": ok(Action.THREAT_LIST_ARCHIVED),
        "list_risks": ok(Action.RISK_LIST),
        "create_risk": ok(Action.RISK_CREATE),
        "assess_risks": ok(Action.RISK_ASSESS),
        "assign_risk_owner": ok(Action.RISK_ASSIGN_OWNER),
        "list_plans": ok(Action.PLAN_LIST),
        "view_risk_settings": ok(Action.RISK_SETTINGS_READ),
        "propose_risk_settings": ok(Action.RISK_SETTINGS_PROPOSE),
        "list_findings": ok(Action.FINDING_LIST),
        "create_finding": ok(Action.FINDING_CREATE),
        "download_risk_register": ok(Action.REPORT_RISK_REGISTER),
        "view_soa": ok(Action.SOA_LIST),
        "edit_soa": ok(Action.SOA_CREATE_DRAFT),
        "download_soa": ok(Action.REPORT_SOA),
        "download_asset_register": ok(Action.REPORT_ASSET_REGISTER),
        "list_delegations": ok(Action.DELEGATION_LIST),
        "create_delegation": ok(Action.DELEGATION_CREATE),
        # Zastępstwo za inną osobę (delegator_id różny od pytającego) – Risk Manager.
        "delegate_for_others": permissions.authorize(
            subject, Action.DELEGATION_CREATE, DelegationFacts(delegator_id=0, delegate_id=0),
        ).allowed,
    }
    me = present(user, user).model_dump()
    # Flaga z trybu lokalnego nic nie znaczy, gdy hasłami zarządza Keycloak (frontend nie pokaże formularza zmiany).
    me["must_change_password"] = user.must_change_password and settings.auth_mode == "local"
    return MeRead(**me, abilities=abilities)


def my_responsibilities(db: Session, user: User) -> dict[str, list[dict]]:
    return {resp.value: items for resp, items in responsibilities_of(db, user.id).items()}
