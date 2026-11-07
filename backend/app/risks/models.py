"""Ryzyka i plany mitygacji. Na razie bez zmian względem modelu bazowego (API powstanie w kroku 2.5)."""
import enum
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint, Date, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.assets.models import Asset
from app.core.database import Base
from app.identity.models import User
from app.risks import scoring
from app.threats.models import Threat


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
        return scoring.risk_score(self.likelihood, self.impact)

    @property
    def residual_score(self) -> int | None:
        if self.residual_likelihood is None or self.residual_impact is None:
            return None
        return scoring.risk_score(self.residual_likelihood, self.residual_impact)

    @property
    def level(self) -> str:
        return scoring.risk_level(self.score)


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
