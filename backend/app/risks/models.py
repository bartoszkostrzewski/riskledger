"""Ryzyka, historia ich ocen i plany mitygacji."""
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


# Ocena to para (P, S): albo obie wartości, albo żadna. Te same warunki w ryzyku i w historii ocen.
def _pair_checks(prefix: str, likelihood: str, impact: str, *, required: bool) -> tuple[CheckConstraint, ...]:
    scale = f"{likelihood} BETWEEN 1 AND 5 AND {impact} BETWEEN 1 AND 5"
    if required:
        return (CheckConstraint(scale, name=f"ck_{prefix}"),)
    # Jawne IS NOT NULL: dla (3, NULL) samo BETWEEN dałoby NULL, a CHECK przepuszcza NULL jak prawdę.
    return (CheckConstraint(
        f"({likelihood} IS NULL AND {impact} IS NULL) OR "
        f"({likelihood} IS NOT NULL AND {impact} IS NOT NULL AND {scale})",
        name=f"ck_{prefix}",
    ),)


class Risk(Base):
    """Ryzyko = para (aktywo, zagrożenie) z oceną przed i po zastosowaniu zabezpieczeń.

    Ocena (P, S, wartości szczątkowe) to kopia ostatniego wpisu z `risk_assessments`, zapisywana w tej
    samej transakcji – dzięki temu lista i filtry nie muszą sięgać do historii. Zgłoszenie od właściciela
    aktywa nie ma jeszcze oceny (status `identified`).
    """
    __tablename__ = "risks"
    __table_args__ = (
        UniqueConstraint("asset_id", "threat_id", name="uq_risk_asset_threat"),
        *_pair_checks("risk_inherent", "likelihood", "impact", required=False),
        *_pair_checks("risk_residual", "residual_likelihood", "residual_impact", required=False),
        # Ocena szczątkowa bez nieodłącznej nie ma sensu.
        CheckConstraint("residual_likelihood IS NULL OR likelihood IS NOT NULL", name="ck_risk_residual_after_inherent"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    threat_id: Mapped[int] = mapped_column(ForeignKey("threats.id", ondelete="RESTRICT"), index=True)
    description: Mapped[str | None] = mapped_column(Text)     # co może się stać (scenariusz)
    vulnerability: Mapped[str | None] = mapped_column(Text)   # podatność wykorzystywana przez zagrożenie

    # Ryzyko nieodłączne (inherent)
    likelihood: Mapped[int | None] = mapped_column(Integer)
    impact: Mapped[int | None] = mapped_column(Integer)
    # Ryzyko szczątkowe (residual) – po wdrożeniu planu
    residual_likelihood: Mapped[int | None] = mapped_column(Integer)
    residual_impact: Mapped[int | None] = mapped_column(Integer)

    # Strategię proponuje Risk Manager, a wybiera właściciel ryzyka (rozdział ról).
    proposed_treatment: Mapped[TreatmentStrategy | None] = mapped_column(
        SAEnum(TreatmentStrategy, name="treatment_strategy")
    )
    treatment: Mapped[TreatmentStrategy | None] = mapped_column(SAEnum(TreatmentStrategy, name="treatment_strategy"))
    status: Mapped[RiskStatus] = mapped_column(SAEnum(RiskStatus, name="risk_status"), default=RiskStatus.IDENTIFIED)
    risk_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    # Kto zgłosił ryzyko. RESTRICT jak w audit logu: konta się tylko dezaktywuje.
    reported_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    asset: Mapped[Asset] = relationship(back_populates="risks")
    threat: Mapped[Threat] = relationship(back_populates="risks")
    risk_owner: Mapped[User | None] = relationship(foreign_keys=[risk_owner_id])
    reported_by: Mapped[User | None] = relationship(foreign_keys=[reported_by_id])
    plans: Mapped[list["MitigationPlan"]] = relationship(back_populates="risk", cascade="all, delete-orphan")
    assessments: Mapped[list["RiskAssessment"]] = relationship(
        back_populates="risk", order_by="RiskAssessment.id",
    )

    @property
    def assessed(self) -> bool:
        return self.likelihood is not None

    @property
    def score(self) -> int | None:
        return scoring.risk_score(self.likelihood, self.impact) if self.assessed else None

    @property
    def level(self) -> str | None:
        return scoring.risk_level(self.score) if self.score is not None else None

    @property
    def residual_score(self) -> int | None:
        if self.residual_likelihood is None or self.residual_impact is None:
            return None
        return scoring.risk_score(self.residual_likelihood, self.residual_impact)

    @property
    def residual_level(self) -> str | None:
        return scoring.risk_level(self.residual_score) if self.residual_score is not None else None


class RiskAssessment(Base):
    """Historia ocen: każda ocena Risk Managera to nowy wiersz, nic nie jest nadpisywane."""
    __tablename__ = "risk_assessments"
    __table_args__ = (
        *_pair_checks("risk_assessment_inherent", "likelihood", "impact", required=True),
        *_pair_checks("risk_assessment_residual", "residual_likelihood", "residual_impact", required=False),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # RESTRICT: ryzyk się nie usuwa, a historia ocen musi przetrwać.
    risk_id: Mapped[int] = mapped_column(ForeignKey("risks.id", ondelete="RESTRICT"), index=True)
    likelihood: Mapped[int] = mapped_column(Integer)
    impact: Mapped[int] = mapped_column(Integer)
    residual_likelihood: Mapped[int | None] = mapped_column(Integer)
    residual_impact: Mapped[int | None] = mapped_column(Integer)
    rationale: Mapped[str | None] = mapped_column(Text)
    assessed_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    risk: Mapped[Risk] = relationship(back_populates="assessments")
    assessed_by: Mapped[User] = relationship()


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
