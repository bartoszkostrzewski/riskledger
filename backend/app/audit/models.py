import enum
from datetime import date, datetime

from sqlalchemy import (
    JSON, CheckConstraint, Date, DateTime, Enum as SAEnum, ForeignKey, Index, Integer, LargeBinary, SmallInteger, String,
    Text, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.identity.models import User


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    ARCHIVE = "archive"
    RESTORE = "restore"
    DELETE = "delete"     # tylko dane pomocnicze (np. pakiet usunięty z opisu aktywa); rejestrów GRC się nie kasuje
    APPROVE = "approve"
    REJECT = "reject"
    # Zdarzenia logowania (ISO 27001 A.8.15). Nieznany e-mail nie trafia tutaj – nie ma konta, którego by dotyczył.
    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    ACCOUNT_LOCKED = "account_locked"
    # Dowód, że dziennik jest regularnie przeglądany (ISO 27001 A.8.15): kto sprawdził łańcuch, kiedy i z jakim wynikiem.
    INTEGRITY_VERIFIED = "integrity_verified"
    # Wygenerowanie raportu: kto, kiedy, co zawierał i hash pliku (dowód, który dokument trafił do odbiorcy).
    REPORT_GENERATED = "report_generated"
    # Codzienny punkt kontrolny łańcucha ze znacznikiem czasu z zewnętrznego TSA (RFC 3161).
    AUDIT_CHECKPOINT_CREATED = "audit_checkpoint_created"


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
        SAEnum(AuditAction, name="audit_action", native_enum=False, length=30)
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


class CheckpointStatus(str, enum.Enum):
    TIMESTAMPED = "timestamped"   # TSA potwierdził stan łańcucha podpisanym znacznikiem czasu
    TSA_FAILED = "tsa_failed"     # TSA niedostępny albo odpowiedź nie potwierdza skrótu – stan zapisany bez znacznika


class AuditCheckpoint(Base):
    """Punkt kontrolny łańcucha audit logu: stan (ostatni wpis i jego hash) potwierdzony znacznikiem czasu TSA.

    Tylko do dopisywania (trigger w Postgresie, jak audit_log). Każdy punkt ma też kopię w plikach poza bazą
    (AUDIT_CHECKPOINT_DIR), więc usunięcie tej tabeli razem z wpisami dziennika da się wykryć.
    """
    __tablename__ = "audit_checkpoints"
    __table_args__ = (
        CheckConstraint(
            "(status = 'TIMESTAMPED' AND tsa_response IS NOT NULL AND gen_time IS NOT NULL) OR "
            "(status = 'TSA_FAILED' AND tsa_response IS NULL AND gen_time IS NULL AND error IS NOT NULL)",
            name="ck_audit_checkpoint_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Stan łańcucha: ostatni wpis (null przy pustym dzienniku), jego hash, liczba wpisów, wersja algorytmu wpisu.
    last_entry_id: Mapped[int | None] = mapped_column(Integer)
    chain_hash: Mapped[str] = mapped_column(String(64))
    entries: Mapped[int] = mapped_column(Integer)
    hash_version: Mapped[int] = mapped_column(SmallInteger)
    # Wersja, w której od tej chwili powstają nowe wpisy – dolna granica dla wpisów po punkcie (null: punkty sprzed tej
    # kolumny; ich treść i token zostają bez zmian).
    writer_version: Mapped[int | None] = mapped_column(SmallInteger)
    status: Mapped[CheckpointStatus] = mapped_column(
        SAEnum(CheckpointStatus, name="checkpoint_status", native_enum=False, length=20)
    )
    tsa_url: Mapped[str] = mapped_column(String(500))
    # Odpowiedź TSA (DER, plik .tsr) z podpisanym tokenem; czas i nazwa TSA odczytane z tokenu.
    tsa_response: Mapped[bytes | None] = mapped_column(LargeBinary)
    gen_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tsa_name: Mapped[str | None] = mapped_column(String(500))
    error: Mapped[str | None] = mapped_column(Text)


class FindingClassification(str, enum.Enum):
    MAJOR_NONCONFORMITY = "major_nonconformity"    # niezgodność krytyczna
    MINOR_NONCONFORMITY = "minor_nonconformity"    # niezgodność drobna
    OBSERVATION = "observation"                    # obserwacja
    OPPORTUNITY = "opportunity"                    # możliwość doskonalenia
    GOOD_PRACTICE = "good_practice"                # dobra praktyka


class FindingStatus(str, enum.Enum):
    OPEN = "open"
    ACTION_PLANNED = "action_planned"
    ACTION_DONE = "action_done"
    CLOSED = "closed"


class AuditFinding(Base):
    """Ustalenie audytowe (ISO 27001 9.2, 10.2). Zgłasza audytor, działanie korygujące wyznacza Risk Manager,
    wykonuje odpowiedzialny, a zamyka audytor INNY niż zgłaszający – bez wyjątku."""
    __tablename__ = "audit_findings"
    __table_args__ = (
        CheckConstraint(
            "(status = 'CLOSED') = (closed_at IS NOT NULL AND closed_by_id IS NOT NULL)",
            name="ck_audit_finding_closed",
        ),
        # Nikt nie zamyka własnego ustalenia – także na poziomie bazy.
        CheckConstraint("closed_by_id IS NULL OR closed_by_id <> reported_by_id", name="ck_audit_finding_independent"),
        CheckConstraint(
            "status NOT IN ('ACTION_PLANNED', 'ACTION_DONE') OR "
            "(corrective_action IS NOT NULL AND action_owner_id IS NOT NULL)",
            name="ck_audit_finding_action",
        ),
        CheckConstraint("status <> 'ACTION_DONE' OR response IS NOT NULL", name="ck_audit_finding_response"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    # native_enum=False: zwykły VARCHAR, bez osobnych typów w Postgresie.
    classification: Mapped[FindingClassification] = mapped_column(
        SAEnum(FindingClassification, name="finding_classification", native_enum=False, length=30)
    )
    status: Mapped[FindingStatus] = mapped_column(
        SAEnum(FindingStatus, name="finding_status", native_enum=False, length=20), default=FindingStatus.OPEN
    )
    # Czego dotyczy (opcjonalnie): aktywo, ryzyko, kontrola Annex A (np. "A.5.15").
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("assets.id", ondelete="RESTRICT"), index=True)
    risk_id: Mapped[int | None] = mapped_column(ForeignKey("risks.id", ondelete="RESTRICT"), index=True)
    annex_a_control: Mapped[str | None] = mapped_column(String(20))

    reported_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Działanie korygujące (Risk Manager) i jego wykonanie (odpowiedzialny albo jego zastępca).
    corrective_action: Mapped[str | None] = mapped_column(Text)
    action_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    action_due_date: Mapped[date | None] = mapped_column(Date)
    action_planned_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    response: Mapped[str | None] = mapped_column(Text)
    response_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    response_on_behalf_of_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Weryfikacja: ostatnie odrzucenie wykonania i zamknięcie.
    review_note: Mapped[str | None] = mapped_column(Text)
    closed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    close_note: Mapped[str | None] = mapped_column(Text)

    asset = relationship("Asset")
    risk = relationship("Risk")
    reported_by: Mapped[User] = relationship(foreign_keys=[reported_by_id])
    action_owner: Mapped[User | None] = relationship(foreign_keys=[action_owner_id])
    response_by: Mapped[User | None] = relationship(foreign_keys=[response_by_id])
    response_on_behalf_of: Mapped[User | None] = relationship(foreign_keys=[response_on_behalf_of_id])
    closed_by: Mapped[User | None] = relationship(foreign_keys=[closed_by_id])
