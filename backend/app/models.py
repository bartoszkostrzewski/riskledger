"""Rejestr modeli: importuje modele wszystkich modułów, żeby Alembic i testy widziały pełne Base.metadata.

Relacje:
  User 1─* Asset (właściciel aktywa)
  Asset 1─* Risk *─1 Threat
  Risk 1─* MitigationPlan
  User 1─* AuditLog (autor zmiany)
"""
from app.assets.models import Asset, AssetType, Classification
from app.audit.models import AuditAction, AuditFinding, AuditLog, FindingClassification, FindingStatus
from app.identity.models import Delegation, Role, RoleRequest, RoleRequestStatus, User
from app.risks.models import (
    AcceptanceStatus, CloseReason, MitigationPlan, PlanStatus, PlanSubmission, Risk, RiskAcceptance, RiskAssessment,
    RiskSettings, RiskStatus, SettingsStatus, SubmissionDecision, TreatmentStrategy,
)
from app.threats.models import Threat, ThreatSource

__all__ = [
    "Asset", "AssetType", "Classification",
    "AuditAction", "AuditFinding", "AuditLog", "FindingClassification", "FindingStatus",
    "Delegation", "Role", "RoleRequest", "RoleRequestStatus", "User",
    "AcceptanceStatus", "CloseReason", "MitigationPlan", "PlanStatus", "PlanSubmission", "Risk", "RiskAcceptance",
    "RiskAssessment", "RiskSettings",
    "RiskStatus", "SettingsStatus", "SubmissionDecision", "TreatmentStrategy",
    "Threat", "ThreatSource",
]
