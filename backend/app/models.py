"""Model danych GRC zgodny z podejściem ISO/IEC 27001 (zarządzanie ryzykiem wg 27005).

Relacje:
  User 1─* Asset (właściciel aktywa)
  Asset 1─* Risk *─1 Threat
  Risk 1─* MitigationPlan
"""
import enum
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint, Date, DateTime, Enum as SAEnum, ForeignKey, Integer,
    String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ───────────────────────────── Enumy ─────────────────────────────
class Role(str, enum.Enum):
    ADMIN = "admin"
    RISK_MANAGER = "risk_manager"
    ASSET_OWNER = "asset_owner"
    AUDITOR = "auditor"          # tylko odczyt


class AssetType(str, enum.Enum):
    INFORMATION = "information"
    SOFTWARE = "software"
    HARDWARE = "hardware"
    SERVICE = "service"
    PEOPLE = "people"
    FACILITY = "facility"


class Classification(str, enum.Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    SECRET = "secret"


class ThreatSource(str, enum.Enum):
    HUMAN_DELIBERATE = "human_deliberate"
    HUMAN_ACCIDENTAL = "human_accidental"
    TECHNICAL = "technical"
    ENVIRONMENTAL = "environmental"


class RiskStatus(str, enum.Enum):
    IDENTIFIED = "identified"
    ASSESSED = "assessed"
    TREATING = "treating"
    ACCEPTED = "accepted"
    CLOSED = "closed"


class TreatmentStrategy(str, enum.Enum):
    MITIGATE = "mitigate"        # redukcja
    ACCEPT = "accept"            # akceptacja
    TRANSFER = "transfer"        # transfer (np. ubezpieczenie)
    AVOID = "avoid"              # unikanie


class PlanStatus(str, enum.Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    OVERDUE = "overdue"


# ───────────────────────────── Modele ─────────────────────────────
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(SAEnum(Role, name="user_role"), default=Role.ASSET_OWNER)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    assets: Mapped[list["Asset"]] = relationship(back_populates="owner")


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        CheckConstraint("confidentiality BETWEEN 1 AND 5", name="ck_asset_c"),
        CheckConstraint("integrity BETWEEN 1 AND 5", name="ck_asset_i"),
        CheckConstraint("availability BETWEEN 1 AND 5", name="ck_asset_a"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    asset_type: Mapped[AssetType] = mapped_column(SAEnum(AssetType, name="asset_type"))
    classification: Mapped[Classification] = mapped_column(
        SAEnum(Classification, name="classification"), default=Classification.INTERNAL
    )
    location: Mapped[str | None] = mapped_column(String(200))

    # Skala CIA: 1 (niska) … 5 (krytyczna)
    confidentiality: Mapped[int] = mapped_column(Integer, default=1)
    integrity: Mapped[int] = mapped_column(Integer, default=1)
    availability: Mapped[int] = mapped_column(Integer, default=1)

    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    owner: Mapped[User | None] = relationship(back_populates="assets")
    risks: Mapped[list["Risk"]] = relationship(back_populates="asset", cascade="all, delete-orphan")

    @property
    def criticality(self) -> int:
        """Wartość aktywa = max(C, I, A) – typowe podejście konserwatywne."""
        return max(self.confidentiality, self.integrity, self.availability)


class Threat(Base):
    """Katalog zagrożeń (np. z ISO 27005 Annex / BSI IT-Grundschutz)."""
    __tablename__ = "threats"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[ThreatSource] = mapped_column(SAEnum(ThreatSource, name="threat_source"))

    risks: Mapped[list["Risk"]] = relationship(back_populates="threat")


class Risk(Base):
    """Ryzyko = para (aktywo, zagrożenie) z oceną przed i po zastosowaniu zabezpieczeń."""
    __tablename__ = "risks"
    __table_args__ = (
        UniqueConstraint("asset_id", "threat_id", name="uq_risk_asset_threat"),
        CheckConstraint("likelihood BETWEEN 1 AND 5", name="ck_risk_likelihood"),
        CheckConstraint("impact BETWEEN 1 AND 5", name="ck_risk_impact"),
        CheckConstraint("residual_likelihood IS NULL OR residual_likelihood BETWEEN 1 AND 5", name="ck_risk_res_l"),
        CheckConstraint("residual_impact IS NULL OR residual_impact BETWEEN 1 AND 5", name="ck_risk_res_i"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    threat_id: Mapped[int] = mapped_column(ForeignKey("threats.id", ondelete="RESTRICT"), index=True)
    vulnerability: Mapped[str | None] = mapped_column(Text)   # podatność wykorzystywana przez zagrożenie

    # Ryzyko nieodłączne (inherent)
    likelihood: Mapped[int] = mapped_column(Integer)
    impact: Mapped[int] = mapped_column(Integer)
    # Ryzyko szczątkowe (residual) – po wdrożeniu planu
    residual_likelihood: Mapped[int | None] = mapped_column(Integer)
    residual_impact: Mapped[int | None] = mapped_column(Integer)

    treatment: Mapped[TreatmentStrategy | None] = mapped_column(SAEnum(TreatmentStrategy, name="treatment_strategy"))
    status: Mapped[RiskStatus] = mapped_column(SAEnum(RiskStatus, name="risk_status"), default=RiskStatus.IDENTIFIED)
    risk_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    asset: Mapped[Asset] = relationship(back_populates="risks")
    threat: Mapped[Threat] = relationship(back_populates="risks")
    risk_owner: Mapped[User | None] = relationship()
    plans: Mapped[list["MitigationPlan"]] = relationship(back_populates="risk", cascade="all, delete-orphan")

    @property
    def score(self) -> int:
        return self.likelihood * self.impact

    @property
    def residual_score(self) -> int | None:
        if self.residual_likelihood is None or self.residual_impact is None:
            return None
        return self.residual_likelihood * self.residual_impact

    @property
    def level(self) -> str:
        s = self.score
        return "low" if s <= 4 else "medium" if s <= 9 else "high" if s <= 16 else "critical"


class MitigationPlan(Base):
    __tablename__ = "mitigation_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    risk_id: Mapped[int] = mapped_column(ForeignKey("risks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    annex_a_control: Mapped[str | None] = mapped_column(String(20))  # np. "A.8.13" (ISO 27001:2022)
    status: Mapped[PlanStatus] = mapped_column(SAEnum(PlanStatus, name="plan_status"), default=PlanStatus.PLANNED)
    responsible_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    due_date: Mapped[date | None] = mapped_column(Date)
    completed_at: Mapped[date | None] = mapped_column(Date)

    risk: Mapped[Risk] = relationship(back_populates="plans")
    responsible: Mapped[User | None] = relationship()
