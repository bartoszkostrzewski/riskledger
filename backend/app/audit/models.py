import enum
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum as SAEnum, ForeignKey, Index, Integer, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.identity.models import User


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    ARCHIVE = "archive"
    RESTORE = "restore"
    APPROVE = "approve"
    REJECT = "reject"
    # Zdarzenia logowania (ISO 27001 A.8.15). Nieznany e-mail nie trafia tutaj – nie ma konta, którego by dotyczył.
    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    ACCOUNT_LOCKED = "account_locked"
    # Dowód, że dziennik jest regularnie przeglądany (ISO 27001 A.8.15): kto sprawdził łańcuch, kiedy i z jakim wynikiem.
    INTEGRITY_VERIFIED = "integrity_verified"


class AuditLog(Base):
    """Dziennik audytowy: kto, co i kiedy zmienił. Tylko dopisywanie, API nie pozwala edytować ani usuwać wpisów."""
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # RESTRICT zamiast SET NULL: wpisów nie wolno zmieniać (trigger w Postgresie), więc konto z historią
    # w dzienniku nie może zostać usunięte. Konta i tak się tylko dezaktywuje.
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    # Kopia e-maila: wpis zostaje czytelny niezależnie od losów konta (np. po przejściu na Keycloak).
    actor_email: Mapped[str] = mapped_column(String(255))
    # native_enum=False → zwykły VARCHAR zamiast typu ENUM w Postgresie, więc nowe akcje nie wymagają migracji.
    action: Mapped[AuditAction] = mapped_column(
        SAEnum(AuditAction, name="audit_action", native_enum=False, length=20)
    )
    entity_type: Mapped[str] = mapped_column(String(50))   # nazwa tabeli, np. "assets"
    entity_id: Mapped[int] = mapped_column(Integer)
    # {"pole": {"old": ..., "new": ...}}; JSONB w Postgresie, zwykły JSON w SQLite (testy).
    changes: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))

    # Łańcuch hashy (audit/chain.py). UNIQUE na prev_hash: dwa wpisy nie mogą wskazywać tego samego
    # poprzednika, więc baza odrzuci „rozwidlenie” łańcucha zamiast po cichu je zapisać.
    prev_hash: Mapped[str] = mapped_column(String(64), unique=True)
    hash: Mapped[str] = mapped_column(String(64))
    hash_version: Mapped[int] = mapped_column(SmallInteger)

    actor: Mapped[User | None] = relationship()
