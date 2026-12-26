"""Reset dostępu z panelu administratora, gdy hasłami zarządza Keycloak (AUTH_MODE=oidc).

Aplikacja losuje hasło tymczasowe i ustawia je w Keycloaku; administrator widzi je jeden raz i przekazuje
osobiście albo telefonicznie. Keycloak wymusza zmianę przy pierwszym logowaniu, więc potem administrator
nie zna już hasła. Opcjonalnie usuwa też TOTP (zgubiony telefon). Sesje osoby w Keycloaku są kończone,
a zlecenie trafia do audit logu – samego hasła nie zapisujemy nigdzie.
"""
import logging

from sqlalchemy.orm import Session

from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.config import settings
from app.core.errors import BadRequest, Conflict, DomainError, ensure
from app.core.logging import log_event, security_logger
from app.identity.dependencies import subject_of
from app.identity.keycloak_admin import CONFIGURE_TOTP, KeycloakAdmin, KeycloakAdminError, temporary_password
from app.identity.models import User
from app.identity.schemas import PasswordResetRequest, PasswordResetResult
from app.identity import service
from app.identity.service import NOT_FOUND, _get, facts_of
from app.permissions import Action


class KeycloakUnavailable(DomainError):
    """Keycloak nie działa albo odrzucił operację."""
    status_code = 503


def connect() -> KeycloakAdmin:
    if not settings.keycloak_admin_password:
        raise KeycloakUnavailable("Brak konta administracyjnego Keycloaka (KEYCLOAK_ADMIN_PASSWORD) w konfiguracji")
    return KeycloakAdmin(settings.keycloak_admin_url, settings.keycloak_admin_user, settings.keycloak_admin_password)


def reset_password(db: Session, actor: User, user_id: int, payload: PasswordResetRequest) -> PasswordResetResult:
    user = _get(db, user_id)
    ensure(subject_of(actor), Action.USER_RESET_CREDENTIALS, facts_of(user), not_found=NOT_FOUND)
    if not service.credentials_in_keycloak():
        raise Conflict("Hasła są w aplikacji (AUTH_MODE=local) – użyj „Ustaw hasło”")
    if user.id == actor.id:
        raise BadRequest("Własne hasło zmienisz w swoim koncie Keycloaka")
    if not user.is_active:
        raise Conflict("Konto jest nieaktywne – najpierw je aktywuj")

    password = temporary_password()
    try:
        kc = connect()
        kc_user = kc.find_user(user.email)
        if kc_user is None:
            raise Conflict("Ta osoba nie ma jeszcze konta w Keycloaku – uruchom polecenie keycloak-provision")
        kc.set_temporary_password(kc_user["id"], password)
        if payload.reset_otp:
            kc.remove_otp(kc_user["id"])
            kc.require_actions(kc_user, [CONFIGURE_TOTP])
        kc.logout(kc_user["id"])
    except KeycloakAdminError as exc:
        raise KeycloakUnavailable(f"Keycloak odrzucił operację – spróbuj ponownie. Szczegóły: {exc}") from exc
    except OSError as exc:   # brak połączenia z Keycloakiem
        raise KeycloakUnavailable(f"Brak połączenia z Keycloakiem: {exc}") from exc

    # Zdarzenie, a nie edycja konta: zapisujemy, co zrobiono – bez hasła.
    audit.record(db, actor=actor, action=AuditAction.UPDATE, entity=user, changes={
        "password": {"old": None, "new": "tymczasowe, zmiana wymagana przy logowaniu"},
        **({"otp_reset": {"old": None, "new": "usunięte urządzenia TOTP"}} if payload.reset_otp else {}),
        "sessions": {"old": None, "new": "zakończone"},
    })
    db.commit()
    log_event(security_logger, logging.INFO, "password_reset", user_id=user.id, actor_id=actor.id, otp_reset=payload.reset_otp)
    return PasswordResetResult(email=user.email, temporary_password=password, otp_reset=payload.reset_otp)
