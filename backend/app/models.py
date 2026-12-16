"""Rejestr modeli: importuje modele wszystkich modułów, żeby Alembic i testy widziały pełne Base.metadata.

Relacje:
  User 1─* Asset (właściciel aktywa)
  Asset 1─* Risk *─1 Threat
  Risk 1─* MitigationPlan
  SoaVersion 1─* SoaEntry (93 kontrole Annex A w każdej wersji)
  User 1─* AuditLog (autor zmiany)
"""
from app.assets.models import (
    Asset, AssetComponent, AssetDependency, AssetType, Classification, ComponentVulnerability, Vulnerability,
)
from app.audit.models import (
    AuditAction, AuditCheckpoint, AuditFinding, AuditLog, CheckpointStatus, FindingClassification, FindingStatus,
)
from app.identity.models import Delegation, Role, RoleRequest, RoleRequestStatus, User
from app.risks.models import (
    AcceptanceStatus, CloseReason, FairAssessment, MitigationPlan, PlanStatus, PlanSubmission, Risk, RiskAcceptance,
    RiskAssessment, RiskSettings, RiskStatus, SettingsStatus, SubmissionDecision, TreatmentStrategy,
)
from app.soa.models import Implementation, SoaEntry, SoaStatus, SoaVersion
from app.threats.models import Threat, ThreatSource

__all__ = [
    "Asset", "AssetComponent", "AssetDependency", "AssetType", "Classification", "ComponentVulnerability", "Vulnerability",
    "AuditAction", "AuditCheckpoint", "AuditFinding", "AuditLog", "CheckpointStatus", "FindingClassification",
    "FindingStatus",
    "Delegation", "Role", "RoleRequest", "RoleRequestStatus", "User",
    "AcceptanceStatus", "CloseReason", "FairAssessment", "MitigationPlan", "PlanStatus", "PlanSubmission", "Risk",
    "RiskAcceptance", "RiskAssessment", "RiskSettings", "RiskStatus", "SettingsStatus", "SubmissionDecision",
    "TreatmentStrategy",
    "Implementation", "SoaEntry", "SoaStatus", "SoaVersion",
    "Threat", "ThreatSource",
]
