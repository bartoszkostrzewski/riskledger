import enum
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Date, DateTime, Enum as SAEnum, ForeignKey, Index, String, Text, UniqueConstraint, func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.identity.roles import Role

if TYPE_CHECKING:
    from app.assets.models import Asset

__all__ = ["Delegation", "MfaSession", "Role", "RoleRequest", "RoleRequestStatus", "User"]

# Jeden typ ENUM w Postgresie dla roli konta i roli we wniosku.
role_enum = SAEnum(Role, name="user_role")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("failed_login_attempts >= 0", name="ck_users_failed_login_attempts"),
        UniqueConstraint("external_id", name="uq_users_external_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(role_enum, default=Role.EMPLOYEE)
    is_active: Mapped[bool] = mapped_column(default=True)
    # Hasło nadane przez administratora (nowe konto, reset) zna on sam, więc właściciel konta musi je zmienić,
    # zanim zrobi cokolwiek innego. Konta z CLI hasło wpisuje sama osoba, dlatego tam flaga zostaje false.
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    # Blokada po serii nieudanych logowań (identity/lockout.py).
    failed_login_attempts: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Identyfikator konta w Keycloaku (claim `sub`). Wiązany przy pierwszym logowaniu przez OIDC
    # po zweryfikowanym e-mailu; potem konto rozpoznajemy wyłącznie po nim (e-mail w Keycloaku może się zmienić).
    external_id: Mapped[str | None] = mapped_column(String(255))

    assets: Mapped[list["Asset"]] = relationship(back_populates="owner")


class RoleRequestStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class RoleRequest(Base):
    """Wniosek o rolę uprzywilejowaną: składa admin, zatwierdza członek zarządu.

    Zapisuje wnioskującego, zatwierdzającego i wykonującego zmianę (to ta sama operacja zatwierdzenia).
    """
    __tablename__ = "role_requests"
    __table_args__ = (
        # Najwyżej jeden oczekujący wniosek na osobę; ostatnia linia obrony przed wyścigiem dwóch adminów.
        Index("uq_role_requests_pending_user", "user_id", unique=True,
              postgresql_where=text("status = 'PENDING'"), sqlite_where=text("status = 'PENDING'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    requested_role: Mapped[Role] = mapped_column(role_enum)
    previous_role: Mapped[Role] = mapped_column(role_enum)
    justification: Mapped[str] = mapped_column(Text)
    status: Mapped[RoleRequestStatus] = mapped_column(
        SAEnum(RoleRequestStatus, name="role_request_status"), default=RoleRequestStatus.PENDING
    )
    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
    # Jednoosobowy zarząd zatwierdził wniosek dotyczący siebie – widoczne dla audytora.
    governance_exception: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    requested_by: Mapped[User] = relationship(foreign_keys=[requested_by_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_id])

    @property
    def user_name(self) -> str:
        return self.user.full_name

    @property
    def user_email(self) -> str:
        # E-mail jednoznacznie wskazuje konto; imię i nazwisko mogą się powtarzać.
        return self.user.email

    @property
    def requested_by_name(self) -> str:
        return self.requested_by.full_name

    @property
    def decided_by_name(self) -> str | None:
        return self.decided_by.full_name if self.decided_by else None


class Delegation(Base):
    """Zastępstwo: zastępca przejmuje wybrane odpowiedzialności osoby zastępowanej na czas od–do.

    Nie zmienia właściciela obiektów i nie przechodzi dalej (zastępca nie przekazuje cudzych odpowiedzialności).
    Aktywne = nieodwołane i dzisiejsza data w [starts_on, ends_on] – wygasa samo, bez zadania w tle.
    """
    __tablename__ = "delegations"
    __table_args__ = (
        CheckConstraint("delegator_id <> delegate_id", name="ck_delegation_not_self"),
        CheckConstraint("ends_on >= starts_on", name="ck_delegation_dates"),
        CheckConstraint("covers_assets OR covers_risks OR covers_tasks", name="ck_delegation_scope"),
        CheckConstraint("(revoked_at IS NULL) = (revoked_by_id IS NULL)", name="ck_delegation_revoked"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    delegator_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    delegate_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    covers_assets: Mapped[bool] = mapped_column(Boolean, default=False)   # właściciel aktywa
    covers_risks: Mapped[bool] = mapped_column(Boolean, default=False)    # właściciel ryzyka
    covers_tasks: Mapped[bool] = mapped_column(Boolean, default=False)    # wykonawca zadania
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    delegator: Mapped[User] = relationship(foreign_keys=[delegator_id])
    delegate: Mapped[User] = relationship(foreign_keys=[delegate_id])
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    revoked_by: Mapped[User | None] = relationship(foreign_keys=[revoked_by_id])

    def scopes(self) -> list[str]:
        """Odpowiedzialności objęte zastępstwem (wartości jak Responsibility)."""
        return [name for name, on in (("asset_owner", self.covers_assets), ("risk_owner", self.covers_risks),
                                      ("assignee", self.covers_tasks)) if on]


class MfaSession(Base):
    """Sesja Keycloaka potwierdzona drugim składnikiem (identity/mfa.py).

    Keycloak wpisuje `otp` do claimu `amr` tylko w pierwszym tokenie po logowaniu; tokeny odnowione w tle i z cichego
    logowania mają pusty `amr`. Sesję i chwilę logowania (`sid`, `auth_time`) niosą jednak wszystkie tokeny tej
    sesji, więc zapamiętujemy, że to logowanie było z kodem. Nowe logowanie ma nowe `sid` i znów wymaga kodu.
    """
    __tablename__ = "mfa_sessions"
    __table_args__ = (UniqueConstraint("session_id", "user_id", name="uq_mfa_session"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(255))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    auth_time: Mapped[int] = mapped_column(BigInteger)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
