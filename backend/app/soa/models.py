"""Deklaracja stosowania (Statement of Applicability, ISO/IEC 27001 6.1.3 d): 93 kontrole Annex A.

Prowadzi ją Risk Manager w wersji roboczej, zatwierdza zarząd. Zatwierdzonych wersji się nie zmienia:
każda zmiana to nowa wersja, więc zawsze wiadomo, jaka deklaracja obowiązywała w danym dniu.
"""
import enum
from datetime import datetime

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
    func, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.identity.models import User


class SoaStatus(str, enum.Enum):
    """draft → pending → approved | rejected. Po odrzuceniu RM zakłada nową wersję roboczą (kopię odrzuconej)."""
    DRAFT = "draft"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Implementation(str, enum.Enum):
    """Stan wdrożenia kontroli, którą uznano za mającą zastosowanie."""
    IMPLEMENTED = "implemented"
    PARTIALLY_IMPLEMENTED = "partially_implemented"
    PLANNED = "planned"
    NOT_IMPLEMENTED = "not_implemented"


class SoaVersion(Base):
    __tablename__ = "soa_versions"
    __table_args__ = (
        # Numer wersji ma tylko zatwierdzona deklaracja (nadawany przy zatwierdzeniu).
        CheckConstraint("(status = 'APPROVED') = (version IS NOT NULL)", name="ck_soa_versions_number"),
        CheckConstraint(
            "status = 'DRAFT' OR (submitted_by_id IS NOT NULL AND submitted_at IS NOT NULL "
            "AND change_summary IS NOT NULL)",
            name="ck_soa_versions_submitted",
        ),
        CheckConstraint(
            "(status IN ('APPROVED', 'REJECTED')) = (decided_by_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="ck_soa_versions_decided",
        ),
        CheckConstraint("status <> 'REJECTED' OR decision_note IS NOT NULL", name="ck_soa_versions_reject_note"),
        # Jedna wersja robocza i jeden wniosek naraz (serwis dodatkowo nie pozwala mieć obu jednocześnie).
        Index("uq_soa_versions_open", "status", unique=True,
              postgresql_where=text("status IN ('DRAFT', 'PENDING')"),
              sqlite_where=text("status IN ('DRAFT', 'PENDING')")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int | None] = mapped_column(Integer, unique=True)
    status: Mapped[SoaStatus] = mapped_column(SAEnum(SoaStatus, name="soa_status", native_enum=False, length=20))
    change_summary: Mapped[str | None] = mapped_column(Text)   # co zmieniono względem poprzedniej wersji
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    submitted_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))   # = obowiązuje od
    decision_note: Mapped[str | None] = mapped_column(Text)

    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    submitted_by: Mapped[User | None] = relationship(foreign_keys=[submitted_by_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_id])
    entries: Mapped[list["SoaEntry"]] = relationship(back_populates="soa_version", order_by="SoaEntry.id")


class SoaEntry(Base):
    """Jedna kontrola w danej wersji: czy ma zastosowanie, dlaczego i na ile jest wdrożona."""
    __tablename__ = "soa_entries"
    __table_args__ = (
        UniqueConstraint("version_id", "control_code", name="uq_soa_entries_control"),
        # Kontrola wyłączona nie ma stanu wdrożenia.
        CheckConstraint("applicable OR implementation IS NULL", name="ck_soa_entries_implementation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("soa_versions.id", ondelete="RESTRICT"), index=True)
    control_code: Mapped[str] = mapped_column(String(10))   # np. "A.8.13" (risks/annex_a.py)
    applicable: Mapped[bool] = mapped_column(Boolean, default=True)
    implementation: Mapped[Implementation | None] = mapped_column(
        SAEnum(Implementation, name="soa_implementation", native_enum=False, length=30),
    )
    # Uzasadnienie włączenia albo wyłączenia (wymaga go norma); puste tylko w wersji roboczej.
    justification: Mapped[str | None] = mapped_column(Text)

    soa_version: Mapped[SoaVersion] = relationship(back_populates="entries")
