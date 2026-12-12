"""Zapamiętane sesje Keycloaka potwierdzone drugim składnikiem (dlaczego – identity/models.py MfaSession).

Klucz to `sid` + `auth_time` z podpisanego tokenu: oba pochodzą z Keycloaka, więc klient ich nie podrobi,
a nowe logowanie (także po wygaśnięciu sesji) ma inne wartości i znów wymaga kodu.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.identity import mfa
from app.identity.models import MfaSession, User

# Sesja Keycloaka trwa najwyżej kilka godzin; starsze wpisy nie mogą już niczego potwierdzić.
RETENTION = timedelta(days=1)


def _key(claims: dict) -> tuple[str, int] | None:
    sid, auth_time = claims.get("sid"), claims.get("auth_time")
    if not isinstance(sid, str) or not sid or not isinstance(auth_time, int):
        return None
    return sid, auth_time


def session_verified(db: Session, user: User, claims: dict) -> bool:
    """Czy token pochodzi z sesji potwierdzonej kodem. Token z kodem zapisuje sesję jako potwierdzoną."""
    key = _key(claims)
    if mfa.has_second_factor(claims.get("amr")):
        if key is not None:
            _remember(db, user, *key)
        return True
    if key is None:
        return False
    return db.scalar(select(MfaSession.id).where(
        MfaSession.session_id == key[0], MfaSession.user_id == user.id, MfaSession.auth_time == key[1],
    )) is not None


def _remember(db: Session, user: User, session_id: str, auth_time: int) -> None:
    exists = db.scalar(select(MfaSession.id).where(MfaSession.session_id == session_id,
                                                   MfaSession.user_id == user.id))
    if exists is not None:
        return
    db.execute(delete(MfaSession).where(MfaSession.verified_at < datetime.now(timezone.utc) - RETENTION))
    db.add(MfaSession(session_id=session_id, user_id=user.id, auth_time=auth_time))
    try:
        db.commit()
    except IntegrityError:
        # Równoległe żądania z tym samym pierwszym tokenem – wpis zapisało już inne żądanie.
        db.rollback()
