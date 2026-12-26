"""Testy generowane z macierzy uprawnień (scenarios.py): silnik (unit) i endpointy (API)."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from itertools import count
from typing import Any

import pytest
from fastapi.routing import APIRoute

from app import permissions
from app.assets.models import Asset, AssetComponent, AssetDependency, AssetType
from app.audit.models import AuditCheckpoint, CheckpointStatus
from app.audit.models import AuditFinding, FindingClassification, FindingStatus
from app.identity.models import Delegation, RoleRequest, RoleRequestStatus, User
from app.identity.roles import Role
from app.main import app
from app.permissions import (
    AcceptanceFacts, Action, AssetFacts, DelegationFacts, FindingFacts, PlanFacts, RiskFacts, SoaFacts, Subject,
    ThreatFacts, UserFacts,
)
from app.permissions.types import RoleGrantFacts, RoleRequestFacts
from app.risks.models import (
    AcceptanceStatus, MitigationPlan, PlanStatus, PlanSubmission, Risk, RiskAcceptance, RiskSettings, RiskStatus,
    SettingsStatus, TreatmentStrategy,
)
from app.soa.models import Implementation, SoaEntry, SoaStatus, SoaVersion
from app.risks import annex_a
from app.threats.models import Threat, ThreatSource
from tests.authorization.scenarios import OWNER_ROLE, RULES, SCENARIOS, Scenario
from tests.conftest import headers_for

ME, OTHER = 1, 2
# Powód zamknięcia według podstawy: właściciel ryzyka potwierdza redukcję, pozostali – „przestało istnieć”.
CLOSE_REASON = {"risk_owner": "reduced", "none": "no_longer_exists"}


# ───────────────────────────── Silnik (czyste funkcje) ─────────────────────────────
def facts_for(sc: Scenario, me: int = ME, other: int = OTHER) -> Any:
    archived = sc.state == "archived"
    name = sc.action.name
    if name.startswith(("ASSET_", "COMPONENT_", "VULN_")) and name not in ("ASSET_LIST", "ASSET_LIST_ARCHIVED"):
        return AssetFacts(owner_id=me if sc.basis == "asset_owner" else other, archived=archived)
    if sc.action in (Action.ACCEPTANCE_APPROVE, Action.ACCEPTANCE_REJECT, Action.ACCEPTANCE_REVOKE):
        mine = sc.basis == "risk_owner"
        return AcceptanceFacts(risk_owner_id=me if mine else other, decided_by_id=me if mine else other,
                               other_board_members=0 if mine else 1)
    if sc.action in (Action.ACCEPTANCE_REQUEST, Action.ACCEPTANCE_HISTORY):
        return RiskFacts(asset_owner_id=other, risk_owner_id=me if sc.basis == "risk_owner" else None)
    if name.startswith(("RISK_", "FAIR_")) and name not in ("RISK_LIST", "FAIR_SUMMARY"):
        return RiskFacts(asset_owner_id=me if sc.basis == "asset_owner" else other,
                         risk_owner_id=me if sc.basis == "risk_owner" else other if sc.basis == "delegate" else None,
                         close_reason=CLOSE_REASON[sc.basis] if sc.action == Action.RISK_CLOSE else None)
    if name.startswith("FINDING_") and name not in ("FINDING_LIST", "FINDING_CREATE"):
        return FindingFacts(reported_by_id=me if sc.basis == "reporter" else other,
                            action_owner_id=me if sc.basis == "action_owner" else other)
    if sc.action in (Action.SOA_APPROVE, Action.SOA_REJECT):
        mine = sc.basis == "soa_author"
        return SoaFacts(created_by_id=me if mine else other, submitted_by_id=me if mine else other)
    if name.startswith("DELEGATION_") and name != "DELEGATION_LIST":
        mine = sc.basis == "delegator"
        return DelegationFacts(delegator_id=me if mine else other, delegate_id=3, created_by_id=me if mine else other)
    if name.startswith("PLAN_") and name not in ("PLAN_LIST", "PLAN_CREATE"):
        return PlanFacts(responsible_id=me if sc.basis == "assignee" else other,
                         risk_owner_id=me if sc.basis == "risk_owner" else None, asset_owner_id=other)
    if name.startswith("THREAT_") and name not in ("THREAT_LIST", "THREAT_LIST_ARCHIVED", "THREAT_CREATE"):
        return ThreatFacts(archived=archived)
    if name in ("USER_READ", "USER_UPDATE"):
        return UserFacts(id=other, role=OWNER_ROLE)
    if sc.action == Action.USER_GRANT_ROLE:
        return RoleGrantFacts(target_id=other, role=Role.ADMIN if sc.basis == "privileged_role" else Role.EMPLOYEE)
    if sc.action == Action.ROLE_REQUEST_CREATE:
        return RoleRequestFacts(target_id=other, requested_role=Role.RISK_MANAGER)
    if sc.action in (Action.ROLE_REQUEST_APPROVE, Action.ROLE_REQUEST_REJECT):
        own = sc.basis == "own_request"
        return RoleRequestFacts(target_id=me if own else other, requested_role=Role.AUDITOR,
                                other_board_members=0 if own else 1)
    return None


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s.id)
def test_engine(sc: Scenario):
    # Zastępca: aktywne zastępstwo osoby OTHER we wszystkich zakresach.
    substitutes = (frozenset((scope, OTHER) for scope in ("asset_owner", "risk_owner", "assignee"))
                   if sc.basis == "delegate" else frozenset())
    decision = permissions.authorize(Subject(id=ME, role=sc.role, substitutes=substitutes), sc.action, facts_for(sc))
    assert decision.allowed is sc.allowed, decision.reason
    if not sc.allowed:
        assert decision.reason, "odmowa musi wyjaśniać, kto może wykonać operację"
        if sc.action.name.endswith("_READ"):
            # Przy innych akcjach 404 wynika z wcześniejszego sprawdzenia odczytu w serwisie.
            assert decision.hide is (sc.deny_status == 404)


def test_every_action_has_rules_in_matrix():
    assert {r.action for r in RULES} == set(Action)


@pytest.mark.parametrize("role", list(Role))
def test_inactive_subject_is_always_denied(role):
    subject = Subject(id=ME, role=role, is_active=False)
    assert not any(permissions.authorize(subject, action, None) for action in Action)


# ───────────────────────────── Endpointy (HTTP) ─────────────────────────────
@dataclass(frozen=True)
class Call:
    method: str
    path: str                    # szablon jak w routerze, np. /api/v1/assets/{asset_id}
    body: Any = None
    params: dict | None = None


@dataclass
class World:
    basis: str
    me: Any = None
    asset_id: int = 0
    asset_owner_id: int = 0
    threat_id: int = 0
    threat2_id: int = 0       # zagrożenie bez ryzyka na aktywie (nowe zgłoszenie)
    risk_id: int = 0
    user_id: int = 0          # „inna osoba”: właściciel cudzego aktywa, autor cudzych działań
    colleague_id: int = 0     # osoba bez odpowiedzialności (cel zmiany roli, nowy właściciel)
    request_id: int = 0       # oczekujący wniosek o rolę
    plan_id: int = 0
    settings_id: int = 0      # oczekujący wniosek o zmianę apetytu
    acceptance_id: int = 0
    delegation_id: int = 0
    finding_id: int = 0
    soa_id: int = 0           # wersja deklaracji w stanie potrzebnym dla operacji
    component_id: int = 0     # pakiet w aktywie (aktywo typu oprogramowanie)
    link_target_id: int = 0   # aktywo podstawowe, którego aktywo jeszcze nie wspiera
    linked_id: int = 0        # aktywo podstawowe, które aktywo już wspiera
    checkpoint_id: int = 0    # zapisany punkt kontrolny audit logu


_emails = count(1)

ENDPOINTS: dict[Action, Any] = {
    Action.USER_LIST: lambda w: Call("GET", "/api/v1/users"),
    Action.USER_READ: lambda w: Call("GET", "/api/v1/users/{user_id}"),
    Action.USER_CREATE: lambda w: Call("POST", "/api/v1/users", {
        "email": f"nowy{next(_emails)}@example.com", "full_name": "Nowe Konto",
        "role": OWNER_ROLE.value, "password": "dlugie-haslo-123",
    }),
    Action.USER_UPDATE: lambda w: Call("PATCH", "/api/v1/users/{user_id}", {"full_name": "Zmienione Nazwisko"}),
    Action.USER_RESET_CREDENTIALS: lambda w: Call("POST", "/api/v1/users/{user_id}/password-reset", {}),
    Action.USER_DIRECTORY: lambda w: Call("GET", "/api/v1/users/directory"),
    Action.USER_GRANT_ROLE: lambda w: Call("PATCH", "/api/v1/users/{colleague_id}", {
        "role": "admin" if w.basis == "privileged_role" else "employee",
    }),

    Action.ROLE_REQUEST_CREATE: lambda w: Call("POST", "/api/v1/role-requests", {
        "user_id": w.user_id, "role": "board", "justification": "Nowy członek zarządu od 1 grudnia",
    }),
    Action.ROLE_REQUEST_LIST: lambda w: Call("GET", "/api/v1/role-requests"),
    Action.ROLE_REQUEST_APPROVE: lambda w: Call("POST", "/api/v1/role-requests/{request_id}/approve", {}),
    Action.ROLE_REQUEST_REJECT: lambda w: Call("POST", "/api/v1/role-requests/{request_id}/reject",
                                               {"note": "Brak uzasadnienia biznesowego"}),

    Action.ASSET_LIST: lambda w: Call("GET", "/api/v1/assets"),
    Action.ASSET_LIST_ARCHIVED: lambda w: Call("GET", "/api/v1/assets", params={"include_archived": "true"}),
    Action.ASSET_READ: lambda w: Call("GET", "/api/v1/assets/{asset_id}"),
    Action.ASSET_CREATE: lambda w: Call("POST", "/api/v1/assets", {
        "name": "Nowe aktywo", "asset_type": "software", "confidentiality": 1, "integrity": 1, "availability": 1,
        "owner_id": w.asset_owner_id,
    }),
    Action.ASSET_UPDATE: lambda w: Call("PATCH", "/api/v1/assets/{asset_id}", {"name": "Nowa nazwa"}),
    Action.ASSET_CHANGE_OWNER: lambda w: Call("PATCH", "/api/v1/assets/{asset_id}", {"owner_id": w.colleague_id}),
    Action.ASSET_ARCHIVE: lambda w: Call("POST", "/api/v1/assets/{asset_id}/archive"),
    Action.ASSET_RESTORE: lambda w: Call("POST", "/api/v1/assets/{asset_id}/restore"),

    Action.THREAT_LIST: lambda w: Call("GET", "/api/v1/threats"),
    Action.THREAT_LIST_ARCHIVED: lambda w: Call("GET", "/api/v1/threats", params={"include_archived": "true"}),
    Action.THREAT_READ: lambda w: Call("GET", "/api/v1/threats/{threat_id}"),
    Action.THREAT_CREATE: lambda w: Call("POST", "/api/v1/threats", {"name": "Nowe zagrożenie", "source": "technical"}),
    Action.THREAT_UPDATE: lambda w: Call("PATCH", "/api/v1/threats/{threat_id}", {"description": "Opis"}),
    Action.THREAT_ARCHIVE: lambda w: Call("POST", "/api/v1/threats/{threat_id}/archive"),
    Action.THREAT_RESTORE: lambda w: Call("POST", "/api/v1/threats/{threat_id}/restore"),

    Action.RISK_LIST: lambda w: Call("GET", "/api/v1/risks"),
    Action.RISK_MATRIX: lambda w: Call("GET", "/api/v1/risks/matrix", params={"mode": "residual"}),
    Action.DASHBOARD_READ: lambda w: Call("GET", "/api/v1/dashboard/summary"),
    Action.RISK_READ: lambda w: Call("GET", "/api/v1/risks/{risk_id}"),
    Action.RISK_HISTORY: lambda w: Call("GET", "/api/v1/risks/{risk_id}/assessments"),
    Action.FAIR_READ: lambda w: Call("GET", "/api/v1/risks/{risk_id}/fair"),
    Action.FAIR_RUN: lambda w: Call("POST", "/api/v1/risks/{risk_id}/fair", {
        "frequency_min": 0.5, "frequency_most_likely": 1, "frequency_max": 4,
        "loss_min": 10000, "loss_most_likely": 50000, "loss_max": 300000,
        "rationale": "Dane o incydentach z ostatnich 3 lat",
    }),
    Action.FAIR_SUMMARY: lambda w: Call("GET", "/api/v1/dashboard/fair"),
    Action.RISK_CREATE: lambda w: Call("POST", "/api/v1/risks", {"asset_id": w.asset_id, "threat_id": w.threat2_id}),
    Action.RISK_ASSESS: lambda w: Call("POST", "/api/v1/risks/{risk_id}/assessments", {"likelihood": 4, "impact": 3}),
    Action.RISK_UPDATE: lambda w: Call("PATCH", "/api/v1/risks/{risk_id}", {"vulnerability": "Brak kopii offline"}),
    Action.RISK_ASSIGN_OWNER: lambda w: Call("PATCH", "/api/v1/risks/{risk_id}", {"risk_owner_id": w.colleague_id}),
    Action.RISK_CHOOSE_TREATMENT: lambda w: Call("POST", "/api/v1/risks/{risk_id}/treatment", {"treatment": "mitigate"}),
    Action.RISK_CLOSE: lambda w: Call("POST", "/api/v1/risks/{risk_id}/close", {
        "reason": CLOSE_REASON[w.basis], "justification": "System wycofany z użytku w październiku",
    }),

    Action.FINDING_LIST: lambda w: Call("GET", "/api/v1/findings"),
    Action.FINDING_READ: lambda w: Call("GET", "/api/v1/findings/{finding_id}"),
    Action.FINDING_CREATE: lambda w: Call("POST", "/api/v1/findings", {
        "title": "Brak przeglądu uprawnień", "description": "Uprawnienia nie były przeglądane od roku",
        "classification": "minor_nonconformity", "annex_a_control": "A.5.18",
    }),
    Action.FINDING_PLAN: lambda w: Call("POST", "/api/v1/findings/{finding_id}/action", {
        "corrective_action": "Kwartalny przegląd uprawnień", "action_owner_id": w.colleague_id,
    }),
    Action.FINDING_REPORT: lambda w: Call("POST", "/api/v1/findings/{finding_id}/done", {"response": "Przegląd wykonany"}),
    Action.FINDING_CLOSE: lambda w: Call("POST", "/api/v1/findings/{finding_id}/close", {}),
    Action.FINDING_REJECT: lambda w: Call("POST", "/api/v1/findings/{finding_id}/reject", {"note": "Brak dowodu"}),

    Action.DELEGATION_LIST: lambda w: Call("GET", "/api/v1/delegations"),
    Action.DELEGATION_CREATE: lambda w: Call("POST", "/api/v1/delegations", {
        "delegator_id": w.me.id if w.basis == "delegator" else w.user_id, "delegate_id": w.colleague_id,
        "covers_tasks": True, "starts_on": date.today().isoformat(),
        "ends_on": (date.today() + timedelta(days=7)).isoformat(), "reason": "Urlop wypoczynkowy",
    }),
    Action.DELEGATION_REVOKE: lambda w: Call("POST", "/api/v1/delegations/{delegation_id}/revoke"),

    Action.ACCEPTANCE_LIST: lambda w: Call("GET", "/api/v1/acceptances"),
    Action.ACCEPTANCE_HISTORY: lambda w: Call("GET", "/api/v1/risks/{risk_id}/acceptances"),
    Action.ACCEPTANCE_REQUEST: lambda w: Call("POST", "/api/v1/risks/{risk_id}/acceptances", {
        "justification": "Koszt zabezpieczeń przewyższa możliwą stratę",
        "valid_until": (date.today() + timedelta(days=180)).isoformat(),
    }),
    Action.ACCEPTANCE_APPROVE: lambda w: Call("POST", "/api/v1/acceptances/{acceptance_id}/approve", {}),
    Action.ACCEPTANCE_REJECT: lambda w: Call("POST", "/api/v1/acceptances/{acceptance_id}/reject",
                                             {"note": "Za wysokie ryzyko"}),
    Action.ACCEPTANCE_REVOKE: lambda w: Call("POST", "/api/v1/acceptances/{acceptance_id}/revoke",
                                             {"reason": "Zmiana sytuacji biznesowej"}),

    Action.RISK_SETTINGS_READ: lambda w: Call("GET", "/api/v1/risk-settings"),
    Action.RISK_SETTINGS_HISTORY: lambda w: Call("GET", "/api/v1/risk-settings/versions"),
    Action.RISK_SETTINGS_PROPOSE: lambda w: Call("POST", "/api/v1/risk-settings/versions", {
        "appetite": 12, "low_max": 4, "medium_max": 9, "high_max": 16, "justification": "Nowa strategia zarządu na 2027",
    }),
    Action.RISK_SETTINGS_APPROVE: lambda w: Call("POST", "/api/v1/risk-settings/versions/{settings_id}/approve", {}),
    Action.RISK_SETTINGS_REJECT: lambda w: Call("POST", "/api/v1/risk-settings/versions/{settings_id}/reject",
                                                {"note": "Za wysoki apetyt"}),

    Action.PLAN_LIST: lambda w: Call("GET", "/api/v1/plans"),
    Action.PLAN_READ: lambda w: Call("GET", "/api/v1/plans/{plan_id}"),
    Action.PLAN_HISTORY: lambda w: Call("GET", "/api/v1/plans/{plan_id}/submissions"),
    Action.PLAN_CREATE: lambda w: Call("POST", "/api/v1/risks/{risk_id}/plans", {
        "title": "Kopie zapasowe offline", "annex_a_control": "A.8.13", "responsible_id": w.colleague_id,
    }),
    Action.PLAN_UPDATE: lambda w: Call("PATCH", "/api/v1/plans/{plan_id}", {"title": "Kopie offline 3-2-1"}),
    Action.PLAN_START: lambda w: Call("POST", "/api/v1/plans/{plan_id}/start"),
    Action.PLAN_SUBMIT: lambda w: Call("POST", "/api/v1/plans/{plan_id}/submissions", {"evidence": "Raport z testu odtworzenia"}),
    Action.PLAN_VERIFY: lambda w: Call("POST", "/api/v1/plans/{plan_id}/verify", {}),
    Action.PLAN_REJECT: lambda w: Call("POST", "/api/v1/plans/{plan_id}/reject", {"note": "Brak raportu z testu"}),
    Action.PLAN_CANCEL: lambda w: Call("POST", "/api/v1/plans/{plan_id}/cancel", {"reason": "Ryzyko przestało istnieć"}),

    # Pełny dziennik = także cudze działania; własne działania = bez filtra (API zawęża sam).
    Action.AUDIT_READ: lambda w: Call("GET", "/api/v1/audit-log", params={"actor_id": w.user_id}),
    Action.AUDIT_READ_OWN: lambda w: Call("GET", "/api/v1/audit-log"),
    Action.AUDIT_VERIFY: lambda w: Call("GET", "/api/v1/audit-log/verify"),
    Action.AUDIT_CHECKPOINT_LIST: lambda w: Call("GET", "/api/v1/audit-log/checkpoints"),
    Action.AUDIT_CHECKPOINT_DOWNLOAD: lambda w: Call("GET", "/api/v1/audit-log/checkpoints/{checkpoint_id}/json"),
    Action.REPORT_RISK_REGISTER: lambda w: Call("GET", "/api/v1/reports/risk-register.pdf"),
    Action.REPORT_ASSET_REGISTER: lambda w: Call("GET", "/api/v1/reports/asset-register.pdf"),
    Action.ASSET_LINK: lambda w: Call("POST", "/api/v1/assets/{asset_id}/dependencies", {"primary_asset_id": w.link_target_id}),
    Action.ASSET_UNLINK: lambda w: Call("DELETE", "/api/v1/assets/{asset_id}/dependencies/{linked_id}"),
    Action.COMPONENT_LIST: lambda w: Call("GET", "/api/v1/assets/{asset_id}/components"),
    Action.COMPONENT_ADD: lambda w: Call("POST", "/api/v1/assets/{asset_id}/components", {
        "ecosystem": "PyPI", "name": "requests", "version": "2.31.0",
    }),
    Action.COMPONENT_UPDATE: lambda w: Call("PATCH", "/api/v1/assets/{asset_id}/components/{component_id}",
                                            {"version": "4.2.2"}),
    Action.COMPONENT_REMOVE: lambda w: Call("DELETE", "/api/v1/assets/{asset_id}/components/{component_id}"),
    Action.VULN_SCAN: lambda w: Call("POST", "/api/v1/assets/{asset_id}/components/scan"),
    Action.REPORT_SOA: lambda w: Call("GET", "/api/v1/reports/soa.pdf", params={"version_id": w.soa_id}),
    Action.SOA_LIST: lambda w: Call("GET", "/api/v1/soa/versions"),
    Action.SOA_READ: lambda w: Call("GET", "/api/v1/soa/versions/{soa_id}"),
    Action.SOA_CREATE_DRAFT: lambda w: Call("POST", "/api/v1/soa/versions"),
    Action.SOA_UPDATE_ENTRY: lambda w: Call("PATCH", "/api/v1/soa/versions/{soa_id}/entries/A.5.1", {
        "justification": "Polityka wymagana przez zarząd",
    }),
    Action.SOA_SUBMIT: lambda w: Call("POST", "/api/v1/soa/versions/{soa_id}/submit", {
        "change_summary": "Pierwsza wersja deklaracji",
    }),
    Action.SOA_APPROVE: lambda w: Call("POST", "/api/v1/soa/versions/{soa_id}/approve", {}),
    Action.SOA_REJECT: lambda w: Call("POST", "/api/v1/soa/versions/{soa_id}/reject", {"note": "Brak uzasadnień"}),
}

# Endpointy dostępne dla każdego zalogowanego albo bez logowania – poza macierzą akcji.
OUTSIDE_MATRIX = {
    ("POST", "/api/v1/auth/login"), ("GET", "/api/v1/auth/me"), ("GET", "/api/v1/auth/me/responsibilities"),
    ("POST", "/api/v1/auth/change-password"),
    ("GET", "/api/v1/auth/config"),   # publiczne: sposób logowania dla frontendu
    ("GET", "/api/v1/plans/annex-a-controls"),   # dane referencyjne
    ("GET", "/health"),
}


FINDING_STATUS_FOR = {
    Action.FINDING_PLAN: FindingStatus.OPEN,
    Action.FINDING_REPORT: FindingStatus.ACTION_PLANNED,
    Action.FINDING_CLOSE: FindingStatus.ACTION_DONE,
    Action.FINDING_REJECT: FindingStatus.ACTION_DONE,
}


def _finding_for(db, sc: Scenario, me, other) -> int:
    """Ustalenie zgłoszone przez me (basis „reporter”) albo innego audytora; działanie me albo other."""
    reporter = me if sc.basis == "reporter" else _other_auditor(db)
    status = FINDING_STATUS_FOR.get(sc.action, FindingStatus.OPEN)
    planned = status in (FindingStatus.ACTION_PLANNED, FindingStatus.ACTION_DONE)
    finding = AuditFinding(
        title="Brak przeglądu uprawnień", description="Uprawnienia nie były przeglądane",
        classification=FindingClassification.MINOR_NONCONFORMITY, status=status, reported_by_id=reporter.id,
        corrective_action="Kwartalny przegląd" if planned else None,
        action_owner_id=(me.id if sc.basis == "action_owner" else other.id) if planned or sc.basis == "action_owner"
        else None,
        response="Wykonane" if status == FindingStatus.ACTION_DONE else None,
    )
    db.add(finding)
    db.flush()
    return finding.id


def _soa_for(db, sc: Scenario, me, other) -> int:
    """Kompletna wersja deklaracji: oczekująca (decyzja zarządu) albo robocza (pozostałe operacje)."""
    if sc.action == Action.SOA_CREATE_DRAFT or not (sc.action.name.startswith("SOA_") or sc.action == Action.REPORT_SOA):
        return 0
    author = me if sc.basis == "soa_author" else other
    pending = sc.action in (Action.SOA_APPROVE, Action.SOA_REJECT)
    version = SoaVersion(
        status=SoaStatus.PENDING if pending else SoaStatus.DRAFT, created_by_id=author.id,
        submitted_by_id=author.id if pending else None,
        submitted_at=datetime.now(timezone.utc) if pending else None,
        change_summary="Pierwsza wersja" if pending else None,
    )
    db.add(version)
    db.flush()
    db.add_all(SoaEntry(version_id=version.id, control_code=c.code, applicable=True,
                        implementation=Implementation.IMPLEMENTED, justification="Wymaganie organizacji")
               for c in annex_a.CONTROLS)
    db.flush()
    return version.id


def _other_auditor(db):
    auditor = User(email=f"audytor{next(_emails)}@example.com", full_name="Inny Audytor", role=Role.AUDITOR,
                   hashed_password="x")
    db.add(auditor)
    db.flush()
    return auditor


def _delegation_for(db, sc: Scenario, me, other, colleague) -> int:
    """Zastępstwo w świecie testowym: me zastępuje other (basis „delegate”) albo do odwołania (DELEGATION_REVOKE)."""
    today = date.today()
    if sc.basis == "delegate":
        delegator, delegate = other, me
    elif sc.action == Action.DELEGATION_REVOKE:
        delegator, delegate = (me if sc.basis == "delegator" else other), colleague
    else:
        return 0
    delegation = Delegation(delegator_id=delegator.id, delegate_id=delegate.id, covers_assets=True, covers_risks=True,
                            covers_tasks=True, starts_on=today - timedelta(days=1), ends_on=today + timedelta(days=7),
                            reason="Urlop", created_by_id=delegator.id)
    db.add(delegation)
    db.flush()
    return delegation.id


ACCEPTANCE_ACTIONS = (Action.ACCEPTANCE_REQUEST, Action.ACCEPTANCE_APPROVE, Action.ACCEPTANCE_REJECT,
                      Action.ACCEPTANCE_REVOKE)


def _acceptance_for(db, sc: Scenario, risk: Risk, me, other) -> int:
    """Ryzyko ze strategią akceptacji; wniosek oczekujący (decyzja zarządu) albo ważna akceptacja (cofnięcie)."""
    if sc.action not in ACCEPTANCE_ACTIONS:
        return 0
    risk.treatment = TreatmentStrategy.ACCEPT
    if sc.action == Action.ACCEPTANCE_REQUEST:
        return 0
    mine = sc.basis == "risk_owner"
    revoking = sc.action == Action.ACCEPTANCE_REVOKE
    if revoking:
        risk.status = RiskStatus.ACCEPTED
    acceptance = RiskAcceptance(
        risk_id=risk.id, accepted_score=9, settings_id=1, appetite=9, within_appetite=revoking,
        justification="Akceptacja testowa", valid_until=date.today() + timedelta(days=90),
        requested_by_id=me.id if mine else other.id,
        status=AcceptanceStatus.VALID if revoking else AcceptanceStatus.PENDING,
        decided_by_id=(me.id if mine else other.id) if revoking else None,
        decided_at=datetime.now(timezone.utc) if revoking else None,
    )
    db.add(acceptance)
    db.flush()
    return acceptance.id


# Stan zadania potrzebny, żeby operacja w ogóle była możliwa (inaczej 409 zamiast 200).
PLAN_STATUS_FOR = {
    Action.RISK_CLOSE: PlanStatus.VERIFIED,     # zamknięcie wymaga zweryfikowanych zadań
    Action.PLAN_START: PlanStatus.ASSIGNED,
    Action.PLAN_SUBMIT: PlanStatus.IN_PROGRESS,
    Action.PLAN_VERIFY: PlanStatus.SUBMITTED,
    Action.PLAN_REJECT: PlanStatus.SUBMITTED,
}



class _QuietKeycloak:
    """Keycloak, który przyjmuje każde zlecenie – macierz sprawdza tylko autoryzację endpointu resetu."""
    def find_user(self, email):
        return {"id": "kc-1", "email": email}

    def set_temporary_password(self, user_id, password):
        pass

    def remove_otp(self, user_id):
        return 0

    def require_actions(self, *args):
        pass

    def logout(self, user_id):
        pass


@pytest.fixture(autouse=True)
def keycloak_credentials(monkeypatch):
    # Reset hasła działa tylko z Keycloakiem; logowanie w testach zostaje lokalne (tokeny z headers_for).
    from app.identity import password_reset, service
    monkeypatch.setattr(service, "credentials_in_keycloak", lambda: True)
    monkeypatch.setattr(password_reset, "connect", _QuietKeycloak)


@pytest.fixture
def world(db, make_user):
    def build(sc: Scenario) -> World:
        me = make_user(sc.role)
        other = make_user(OWNER_ROLE)
        colleague = make_user(OWNER_ROLE)
        make_user(Role.RISK_MANAGER)   # drugi RM: weryfikacja własnego zadania nie jest wyjątkiem
        requester = make_user(Role.ADMIN)
        archived_at = datetime.now(timezone.utc) if sc.state == "archived" else None
        owner_id = me.id if sc.basis == "asset_owner" else other.id
        # Pakiety ma tylko oprogramowanie; pozostałe scenariusze – jak dotąd sprzęt.
        kind = AssetType.SOFTWARE if sc.action.name.startswith(("COMPONENT_", "VULN_")) else AssetType.HARDWARE
        asset = Asset(name="Serwer", asset_type=kind, confidentiality=2, integrity=2,
                      availability=2, owner_id=owner_id, archived_at=archived_at)
        threat = Threat(name="Awaria", source=ThreatSource.TECHNICAL, archived_at=archived_at)
        threat2 = Threat(name="Pożar", source=ThreatSource.ENVIRONMENTAL, archived_at=archived_at)
        target = me if sc.basis == "own_request" else colleague
        request = RoleRequest(user_id=target.id, requested_role=Role.AUDITOR, previous_role=target.role,
                              justification="Audytor wewnętrzny na 2027 r.", requested_by_id=requester.id,
                              status=RoleRequestStatus.PENDING)
        db.add_all([asset, threat, threat2, request])
        db.flush()
        # Ryzyko już ocenione: wybór strategii wymaga oceny. Przy zamknięciu – zredukowane do poziomu w apetycie.
        closing = sc.action == Action.RISK_CLOSE
        risk = Risk(asset_id=asset.id, threat_id=threat.id, likelihood=3, impact=3,
                    status=RiskStatus.TREATING if closing else RiskStatus.ASSESSED,
                    residual_likelihood=1 if closing else None, residual_impact=1 if closing else None,
                    risk_owner_id=me.id if sc.basis == "risk_owner" else other.id if sc.basis == "delegate" else None)
        db.add(risk)
        db.flush()
        plan = MitigationPlan(risk_id=risk.id, title="Kopie offline", status=PLAN_STATUS_FOR.get(sc.action, PlanStatus.ASSIGNED),
                              responsible_id=me.id if sc.basis == "assignee" else other.id)
        db.add(plan)
        db.flush()
        if plan.status == PlanStatus.SUBMITTED:
            db.add(PlanSubmission(plan_id=plan.id, evidence="Raport z testu", submitted_by_id=plan.responsible_id))
        settings_id = 0
        if sc.action in (Action.RISK_SETTINGS_APPROVE, Action.RISK_SETTINGS_REJECT):
            # Oczekujący wniosek tylko tutaj: przy wniosku RM drugi oczekujący dałby 409.
            proposal = RiskSettings(appetite=12, low_max=4, medium_max=9, high_max=16, justification="Wniosek RM",
                                    status=SettingsStatus.PENDING)
            db.add(proposal)
            db.flush()
            settings_id = proposal.id
        acceptance_id = _acceptance_for(db, sc, risk, me, other)
        delegation_id = _delegation_for(db, sc, me, other, colleague)
        finding_id = _finding_for(db, sc, me, other)
        soa_id = _soa_for(db, sc, me, other)
        component = AssetComponent(asset_id=asset.id, ecosystem="PyPI", name="django", version="4.2.1")
        # Aktywa podstawowe (informacje innej osoby): jedno już wspierane przez aktywo, drugie jeszcze nie.
        link_target, linked = (Asset(name=n, asset_type=AssetType.INFORMATION, confidentiality=3, integrity=1,
                                     availability=1, owner_id=other.id) for n in ("Dane kadrowe", "Baza klientów"))
        db.add_all([component, link_target, linked])
        db.flush()
        db.add(AssetDependency(supporting_asset_id=asset.id, primary_asset_id=linked.id, created_by_id=other.id))
        checkpoint = AuditCheckpoint(created_at=datetime.now(timezone.utc), last_entry_id=None, chain_hash="0" * 64,
                                     entries=0, hash_version=2, status=CheckpointStatus.TSA_FAILED,
                                     tsa_url="https://tsa.test", error="TSA niedostępny (test)")
        db.add(checkpoint)
        db.flush()
        db.commit()
        return World(sc.basis, me, asset.id, owner_id, threat.id, threat2.id, risk.id, other.id, colleague.id,
                     request.id, plan.id, settings_id, acceptance_id, delegation_id,
                     finding_id, soa_id, component.id, link_target.id, linked.id, checkpoint.id)
    return build


def _url(call: Call, w: World) -> str:
    return call.path.format(asset_id=w.asset_id, threat_id=w.threat_id, risk_id=w.risk_id, user_id=w.user_id,
                            colleague_id=w.colleague_id, request_id=w.request_id, plan_id=w.plan_id,
                            settings_id=w.settings_id, acceptance_id=w.acceptance_id,
                            delegation_id=w.delegation_id, finding_id=w.finding_id, soa_id=w.soa_id,
                            component_id=w.component_id, link_target_id=w.link_target_id, linked_id=w.linked_id,
                            checkpoint_id=w.checkpoint_id)


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s.id)
def test_endpoint(sc: Scenario, client, world):
    w = world(sc)
    call = ENDPOINTS[sc.action](w)
    url = _url(call, w)
    r = client.request(call.method, url, json=call.body, params=call.params, headers=headers_for(w.me))
    if sc.allowed:
        assert r.status_code in (200, 201, 204), r.text
    else:
        assert r.status_code == sc.deny_status, r.text
        assert r.json()["detail"]


# Ten sam zasób w innym formacie: ta sama akcja i te same scenariusze co endpoint z ENDPOINTS.
SAME_ACTION = {
    Action.REPORT_RISK_REGISTER: ("/api/v1/reports/risk-register.csv",),
    Action.REPORT_ASSET_REGISTER: ("/api/v1/reports/asset-register.csv",),
}


@pytest.mark.parametrize(("sc", "path"), [(s, p) for s in SCENARIOS if s.action in SAME_ACTION
                                          for p in SAME_ACTION[s.action]], ids=lambda x: getattr(x, "id", x))
def test_endpoint_in_other_format(sc: Scenario, path, client, world):
    w = world(sc)
    r = client.get(path, headers=headers_for(w.me))
    assert r.status_code == (200 if sc.allowed else sc.deny_status), r.text


def _template(path: str) -> str:
    # Ścieżki z macierzy używają nazw parametrów świata testowego; porównujemy kształt ścieżki.
    import re
    return re.sub(r"\{[^}]+\}", "{}", path)


def test_matrix_covers_every_endpoint():
    routes = {
        (method, _template(route.path))
        for route in app.routes if isinstance(route, APIRoute)
        for method in route.methods
    }
    dummy = World("none")
    covered = {(c.method, _template(c.path)) for c in (fn(dummy) for fn in ENDPOINTS.values())}
    covered |= {(m, _template(p)) for m, p in OUTSIDE_MATRIX}
    covered |= {("GET", _template(p)) for paths in SAME_ACTION.values() for p in paths}
    assert routes - covered == set(), "endpoint bez scenariuszy w macierzy uprawnień"
    assert set(ENDPOINTS) == set(Action)


# ───────────────────────────── Spójność pola `can` z autoryzacją ─────────────────────────────
# Akcja → (klucz w `can`, ścieżka odczytu obiektu). Dla każdego scenariusza `can` musi zgadzać się
# z wynikiem faktycznego wywołania endpointu zapisu.
CAN_KEYS = {
    Action.ASSET_UPDATE: ("edit", "/api/v1/assets/{}"),
    Action.ASSET_CHANGE_OWNER: ("change_owner", "/api/v1/assets/{}"),
    Action.ASSET_ARCHIVE: ("archive", "/api/v1/assets/{}"),
    Action.ASSET_RESTORE: ("restore", "/api/v1/assets/{}"),
    Action.THREAT_UPDATE: ("edit", "/api/v1/threats/{}"),
    Action.THREAT_ARCHIVE: ("archive", "/api/v1/threats/{}"),
    Action.THREAT_RESTORE: ("restore", "/api/v1/threats/{}"),
    Action.RISK_CREATE: ("report_risk", "/api/v1/assets/{}"),   # przycisk przy aktywie
    Action.RISK_ASSESS: ("assess", "/api/v1/risks/{}"),
    Action.RISK_UPDATE: ("edit", "/api/v1/risks/{}"),
    Action.RISK_ASSIGN_OWNER: ("assign_owner", "/api/v1/risks/{}"),
    Action.RISK_CHOOSE_TREATMENT: ("choose_treatment", "/api/v1/risks/{}"),
    Action.PLAN_CREATE: ("add_plan", "/api/v1/risks/{}"),   # przycisk przy ryzyku
    Action.FINDING_PLAN: ("plan", "/api/v1/findings/{}"),
    Action.FINDING_REPORT: ("report", "/api/v1/findings/{}"),
    Action.FINDING_CLOSE: ("close", "/api/v1/findings/{}"),
    Action.FINDING_REJECT: ("reject", "/api/v1/findings/{}"),
    Action.PLAN_UPDATE: ("edit", "/api/v1/plans/{}"),
    Action.PLAN_START: ("start", "/api/v1/plans/{}"),
    Action.PLAN_SUBMIT: ("submit", "/api/v1/plans/{}"),
    Action.PLAN_VERIFY: ("verify", "/api/v1/plans/{}"),
    Action.PLAN_REJECT: ("reject", "/api/v1/plans/{}"),
    Action.PLAN_CANCEL: ("cancel", "/api/v1/plans/{}"),
    Action.USER_UPDATE: ("edit", "/api/v1/users/{}"),
    Action.USER_RESET_CREDENTIALS: ("reset_keycloak_password", "/api/v1/users/{}"),
    Action.FAIR_RUN: ("run_fair", "/api/v1/risks/{}"),
    Action.COMPONENT_ADD: ("manage_components", "/api/v1/assets/{}"),
    Action.VULN_SCAN: ("scan_vulnerabilities", "/api/v1/assets/{}"),
    Action.ASSET_LINK: ("manage_dependencies", "/api/v1/assets/{}"),
    Action.SOA_UPDATE_ENTRY: ("edit", "/api/v1/soa/versions/{}"),
    Action.SOA_SUBMIT: ("submit", "/api/v1/soa/versions/{}"),
    Action.SOA_APPROVE: ("approve", "/api/v1/soa/versions/{}"),
    Action.SOA_REJECT: ("reject", "/api/v1/soa/versions/{}"),
}


@pytest.mark.parametrize("sc", [s for s in SCENARIOS if s.action in CAN_KEYS], ids=lambda s: s.id)
def test_can_matches_endpoint(sc: Scenario, client, world):
    w = world(sc)
    key, read_path = CAN_KEYS[sc.action]
    object_id = (w.user_id if sc.action in (Action.USER_UPDATE, Action.USER_RESET_CREDENTIALS)
                 else w.threat_id if sc.action.name.startswith("THREAT_")
                 else w.asset_id if sc.action == Action.RISK_CREATE
                 else w.risk_id if sc.action == Action.PLAN_CREATE
                 else w.risk_id if sc.action.name.startswith(("RISK_", "FAIR_"))
                 else w.plan_id if sc.action.name.startswith("PLAN_")
                 else w.finding_id if sc.action.name.startswith("FINDING_")
                 else w.soa_id if sc.action.name.startswith("SOA_")
                 else w.asset_id)
    read = client.get(read_path.format(object_id), headers=headers_for(w.me))
    if read.status_code != 200:
        pytest.skip("obiekt poza zakresem odczytu – brak pola `can` do porównania")
    can = read.json()["can"][key]

    call = ENDPOINTS[sc.action](w)
    url = _url(call, w)
    r = client.request(call.method, url, json=call.body, params=call.params, headers=headers_for(w.me))
    assert can is (r.status_code in (200, 201, 204)), f"can.{key}={can}, a endpoint zwrócił {r.status_code}"
