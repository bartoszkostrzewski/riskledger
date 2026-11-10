import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.identity.roles import Role

if TYPE_CHECKING:
    from app.assets.models import Asset

__all__ = ["Role", "RoleRequest", "RoleRequestStatus", "User"]

# Jeden typ ENUM w Postgresie dla roli konta i roli we wniosku.
role_enum = SAEnum(Role, name="user_role")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("failed_login_attempts >= 0", name="ck_users_failed_login_attempts"),)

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
