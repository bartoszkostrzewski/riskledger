from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.risks.models import RiskStatus, TreatmentStrategy
from app.risks.scoring import RISK_MAX, RISK_MIN, RiskLevel

RiskScale = Annotated[int, Field(ge=RISK_MIN, le=RISK_MAX, description="Skala 1–5")]
LongText = Annotated[str, Field(max_length=4000)]


class AssessmentCreate(BaseModel):
    """Ocena Risk Managera. Wartości szczątkowe podaje się parą albo wcale."""
    likelihood: RiskScale
    impact: RiskScale
    residual_likelihood: RiskScale | None = None
    residual_impact: RiskScale | None = None
    rationale: LongText | None = None

    @model_validator(mode="after")
    def _residual_as_pair(self):
        if (self.residual_likelihood is None) != (self.residual_impact is None):
            raise ValueError("Ocena szczątkowa wymaga obu wartości: residual_likelihood i residual_impact")
        return self


class AssessmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    likelihood: int
    impact: int
    score: int
    level: RiskLevel
    residual_likelihood: int | None
    residual_impact: int | None
    residual_score: int | None
    residual_level: RiskLevel | None
    rationale: str | None
    assessed_by_id: int
    assessed_by_name: str
    assessed_at: datetime


class RiskCreate(BaseModel):
    """Zgłoszenie (właściciel aktywa) albo rejestracja (Risk Manager).

    Ocenę i właściciela ryzyka może podać od razu tylko Risk Manager; zgłoszenie bez oceny ma status `identified`.
    """
    asset_id: int
    threat_id: int
    description: LongText | None = None
    vulnerability: LongText | None = None
    risk_owner_id: int | None = None
    assessment: AssessmentCreate | None = None


class RiskUpdate(BaseModel):
    """Częściowa aktualizacja (Risk Manager). null czyści pole. Ocenę zmienia się przez /assessments."""
    description: LongText | None = None
    vulnerability: LongText | None = None
    proposed_treatment: TreatmentStrategy | None = None
    risk_owner_id: int | None = None


class TreatmentChoice(BaseModel):
    """Decyzja właściciela ryzyka o strategii postępowania."""
    treatment: TreatmentStrategy


class RiskRead(BaseModel):
    id: int
    asset_id: int
    asset_name: str
    asset_criticality: int
    suggested_impact: int = Field(description="Podpowiedź skutku z krytyczności aktywa (1→1, 2→3, 3→5)")
    threat_id: int
    threat_code: str | None
    threat_name: str
    description: str | None
    vulnerability: str | None

    likelihood: int | None
    impact: int | None
    score: int | None = Field(description="P × S; null, dopóki ryzyko nie zostało ocenione")
    level: RiskLevel | None
    residual_likelihood: int | None
    residual_impact: int | None
    residual_score: int | None
    residual_level: RiskLevel | None
    assessed_at: datetime | None = Field(description="Data ostatniej oceny")

    proposed_treatment: TreatmentStrategy | None
    treatment: TreatmentStrategy | None
    status: RiskStatus
    risk_owner_id: int | None
    risk_owner_name: str | None
    reported_by_id: int | None
    reported_by_name: str | None
    created_at: datetime

    my_relation: list[str] = Field(default_factory=list, description="asset_owner, risk_owner")
    can: dict[str, bool] = Field(
        default_factory=dict,
        description="Wskazówka dla UI (assess, edit, assign_owner, choose_treatment). Zapis i tak autoryzuje się ponownie",
    )
