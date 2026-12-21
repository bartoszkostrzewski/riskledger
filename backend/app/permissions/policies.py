"""Reguły dostępu wg przyjętego modelu ról: rola → podstawa (odpowiedzialność za obiekt) → warunki.

Każda reguła dostaje fakty o obiekcie albo None. None oznacza pytanie „czy w ogóle możesz to zrobić”
(np. czy pokazać przycisk „Dodaj”); reguły z podstawą w odpowiedzialności odpowiadają wtedy optymistycznie.
"""
from collections.abc import Callable
from typing import Any

from app.identity.roles import BUSINESS_ROLES, PRIVILEGED_ROLES, ROLE_LABEL, Role
from app.permissions.types import (
    AcceptanceFacts, Action, AssetFacts, Decision, DelegationFacts, FindingFacts, PlanFacts, RiskFacts,
    RoleGrantFacts, RoleRequestFacts, SoaFacts, Subject, ThreatFacts, allow, deny,
)

Rule = Callable[[Subject, Any], Decision]

A, RM, EMP, B, AUD = Role.ADMIN, Role.RISK_MANAGER, Role.EMPLOYEE, Role.BOARD, Role.AUDITOR
BUSINESS = tuple(r for r in Role if r in BUSINESS_ROLES)
ALL_ROLES = tuple(Role)
# Archiwum (aktywa i zagrożenia wycofane z ewidencji) widzą RM, zarząd i audytor; pracownik nie.
ARCHIVE_READERS = (RM, B, AUD)


def who(*roles: Role) -> str:
    return " lub ".join(ROLE_LABEL[r] for r in roles)


def _denied(*allowed: Role) -> Decision:
    return deny(f"Brak uprawnień. Tę operację wykonuje: {who(*allowed)}")


def roles(*allowed: Role) -> Rule:
    """Reguła wyłącznie na podstawie roli."""
    def rule(subject: Subject, _facts: Any) -> Decision:
        return allow("role") if subject.role in allowed else _denied(*allowed)
    return rule


NO_BUSINESS_DATA = "Administrator nie ma dostępu do danych biznesowych (aktywa, zagrożenia, ryzyka)"

# Odpowiedzialności (wartości jak w permissions/responsibilities.Responsibility).
ASSET_OWNER, RISK_OWNER, ASSIGNEE = "asset_owner", "risk_owner", "assignee"


def holds(subject: Subject, responsibility: str, person_id: int | None) -> Decision | None:
    """Odpowiedzialność za obiekt: własna albo przez aktywne zastępstwo tej osoby (w tym zakresie).

    Zwraca ALLOW z podstawą (np. "risk_owner" albo "delegate" + on_behalf_of) albo None, gdy brak relacji.
    """
    if person_id is None:
        return None
    if person_id == subject.id:
        return allow(responsibility)
    if (responsibility, person_id) in subject.substitutes:
        return allow("delegate", on_behalf_of=person_id)
    return None


def is_own(subject: Subject, responsibility: str, person_id: int | None) -> bool:
    """Rozdział obowiązków: praca zastępowanej osoby liczy się jak własna (nie zatwierdzasz jej)."""
    return holds(subject, responsibility, person_id) is not None


def business(*allowed: Role) -> Rule:
    """Jak roles(), ale administratorowi wyjaśnia, że dane biznesowe są poza jego zakresem."""
    base = roles(*allowed)

    def rule(subject: Subject, facts: Any) -> Decision:
        return deny(NO_BUSINESS_DATA) if subject.role == A else base(subject, facts)
    return rule


def _read_business_object(subject: Subject, facts: AssetFacts | ThreatFacts | None) -> Decision:
    """Odczyt aktywa lub zagrożenia: role biznesowe; archiwum tylko RM, zarząd i audytor."""
    if subject.role not in BUSINESS:
        return deny(NO_BUSINESS_DATA)
    if facts is not None and facts.archived and subject.role not in ARCHIVE_READERS:
        # Pracownik nie widzi archiwum: odpowiadamy jak przy braku obiektu.
        return deny("Nie znaleziono obiektu", hide=True)
    if isinstance(facts, AssetFacts):
        return holds(subject, ASSET_OWNER, facts.owner_id) or allow("role")
    return allow("role")


# ───────────────────────────── Aktywa ─────────────────────────────
def asset_create(subject: Subject, facts: AssetFacts | None) -> Decision:
    if subject.role == RM:
        return allow("role")
    if subject.role == EMP:
        # Pracownik rejestruje aktywo na siebie i staje się jego właścicielem.
        if facts is None or facts.owner_id == subject.id:
            return allow("asset_owner")
        return deny("Możesz rejestrować aktywa tylko na siebie. Przypisanie innej osobie wykonuje Risk Manager")
    return _denied(RM, EMP)


def asset_update(subject: Subject, facts: AssetFacts | None) -> Decision:
    if subject.role == RM:
        return allow("role")
    if subject.role == EMP:
        if facts is None:
            return allow(ASSET_OWNER)
        if granted := holds(subject, ASSET_OWNER, facts.owner_id):
            return granted
        return deny("Możesz edytować tylko aktywa, których jesteś właścicielem. Pozostałe edytuje Risk Manager")
    return deny("Brak uprawnień. Aktywo edytuje Risk Manager albo jego właściciel (Pracownik)")


# ───────────────────────────── Ryzyka ─────────────────────────────
def read_risk(subject: Subject, facts: RiskFacts | None) -> Decision:
    """RM, zarząd i audytor widzą wszystkie ryzyka; pracownik tylko te, za które odpowiada."""
    if subject.role == A:
        return deny(NO_BUSINESS_DATA)
    if subject.role in (RM, B, AUD) or facts is None:
        return allow("role")
    granted = holds(subject, RISK_OWNER, facts.risk_owner_id) or holds(subject, ASSET_OWNER, facts.asset_owner_id)
    if granted:
        return granted
    # Cudze ryzyko: odpowiadamy jak przy braku obiektu.
    return deny("Nie znaleziono ryzyka", hide=True)


def risk_create(subject: Subject, facts: RiskFacts | None) -> Decision:
    if subject.role == RM:
        return allow("role")
    if subject.role == EMP:
        # Właściciel aktywa (albo jego zastępca) zgłasza ryzyko na tym aktywie (status `identified`, bez oceny).
        if facts is None:
            return allow(ASSET_OWNER)
        if granted := holds(subject, ASSET_OWNER, facts.asset_owner_id):
            return granted
        return deny("Ryzyko zgłaszasz tylko dla aktywów, których jesteś właścicielem. Pozostałe rejestruje Risk Manager")
    return business(RM, EMP)(subject, facts)


def choose_treatment(subject: Subject, facts: RiskFacts | None) -> Decision:
    """Strategię wybiera właściciel ryzyka; Risk Manager może ją tylko zaproponować."""
    if subject.role == RM:
        return deny("Strategię postępowania wybiera właściciel ryzyka. Risk Manager może ją zaproponować")
    if subject.role not in (EMP, B):
        return deny("Strategię postępowania wybiera właściciel ryzyka (Pracownik albo członek zarządu)")
    if facts is None:
        return allow(RISK_OWNER)
    return holds(subject, RISK_OWNER, facts.risk_owner_id) or deny("Strategię wybiera właściciel tego ryzyka")


def close_risk(subject: Subject, facts: RiskFacts | None) -> Decision:
    """Przestało istnieć: Risk Manager. Zredukowane: potwierdza właściciel ryzyka (RM tego nie robi za niego)."""
    if subject.role not in (RM, EMP, B):
        return business(RM, EMP, B)(subject, facts)
    if facts is None or facts.close_reason is None:
        return allow("role")
    if facts.close_reason == "no_longer_exists":
        return allow("role") if subject.role == RM else deny(
            "Ryzyko, które przestało istnieć, zamyka Risk Manager"
        )
    if subject.role != RM and (granted := holds(subject, RISK_OWNER, facts.risk_owner_id)):
        return granted
    return deny("Zamknięcie ryzyka zredukowanego albo zaakceptowanego potwierdza jego właściciel")


# ───────────────────────────── Akceptacja ryzyka ─────────────────────────────
def request_acceptance(subject: Subject, facts: RiskFacts | None) -> Decision:
    """Akceptację składa właściciel ryzyka: w granicach apetytu decyduje sam, ponad apetytem – wniosek do zarządu."""
    if subject.role not in (EMP, B):
        return business(EMP, B)(subject, facts)
    if facts is None:
        return allow(RISK_OWNER)
    return holds(subject, RISK_OWNER, facts.risk_owner_id) or deny("Akceptację składa właściciel tego ryzyka")


def decide_acceptance(subject: Subject, facts: AcceptanceFacts | None) -> Decision:
    """Akceptacja ponad apetytem: członek zarządu inny niż właściciel ryzyka; jednoosobowy zarząd – wyjątek governance."""
    if subject.role != B:
        return business(B)(subject, facts)
    # Zastępca właściciela ryzyka jest w tym samym konflikcie co właściciel.
    if facts is None or not is_own(subject, RISK_OWNER, facts.risk_owner_id):
        return allow("role")
    if facts.other_board_members > 0:
        return deny("Akceptację Twojego ryzyka rozpatruje inny członek zarządu")
    if not facts.governance_confirmed:
        return deny(
            "Jesteś jedynym członkiem zarządu i właścicielem tego ryzyka. Decyzja wymaga jawnego potwierdzenia "
            "wyjątku governance (governance_exception) i uzasadnienia"
        )
    return allow("role", exception=GOVERNANCE_EXCEPTION)


def revoke_acceptance(subject: Subject, facts: AcceptanceFacts | None) -> Decision:
    """Cofa akceptujący (np. właściciel, który zaakceptował w apetycie) albo zarząd."""
    if subject.role == B:
        return allow("role")
    if subject.role == EMP and (facts is None or facts.decided_by_id == subject.id):
        return allow("acceptor")
    if subject.role == A:
        return deny(NO_BUSINESS_DATA)
    return deny("Akceptację cofa osoba, która ją wydała, albo członek zarządu")


# ───────────────────────────── Plany mitygacji ─────────────────────────────
NO_INDEPENDENT_REVIEW = "no_independent_review"


def read_plan(subject: Subject, facts: PlanFacts | None) -> Decision:
    """RM, zarząd i audytor widzą wszystkie plany; pracownik – swoje zadania i plany swoich ryzyk lub aktywów."""
    if subject.role == A:
        return deny(NO_BUSINESS_DATA)
    if subject.role in (RM, B, AUD) or facts is None:
        return allow("role")
    granted = (holds(subject, ASSIGNEE, facts.responsible_id) or holds(subject, RISK_OWNER, facts.risk_owner_id)
               or holds(subject, ASSET_OWNER, facts.asset_owner_id))
    return granted or deny("Nie znaleziono planu", hide=True)


def work_on_plan(subject: Subject, facts: PlanFacts | None) -> Decision:
    """Rozpoczęcie i zgłoszenie wykonania: tylko wykonawca zadania (Pracownik albo Risk Manager)."""
    if subject.role not in (EMP, RM):
        return deny("Zadanie realizuje jego wykonawca (Pracownik albo Risk Manager)")
    if facts is None:
        return allow(ASSIGNEE)
    return holds(subject, ASSIGNEE, facts.responsible_id) or deny(
        "Zadanie realizuje jego wykonawca. Wykonawcę zmienia Risk Manager"
    )


def review_plan(subject: Subject, facts: PlanFacts | None) -> Decision:
    """Weryfikacja zgłoszenia: Risk Manager inny niż wykonawca. Jedyny RM – jako oznaczony wyjątek."""
    if subject.role != RM:
        return business(RM)(subject, facts)
    # Zadanie osoby, którą zastępujesz, jest jak własne – też go nie weryfikujesz.
    if facts is None or not is_own(subject, ASSIGNEE, facts.responsible_id):
        return allow("role")
    if facts.other_risk_managers > 0:
        return deny(
            "Nie weryfikujesz własnego zadania (ani zadania osoby, którą zastępujesz). Weryfikuje inny Risk Manager"
        )
    # Brak drugiego RM: decyzja dozwolona, ale oznaczona i widoczna dla audytora (kontrola następcza).
    return allow("role", exception=NO_INDEPENDENT_REVIEW)


# ───────────────────────────── Ustalenia audytowe ─────────────────────────────
def read_finding(subject: Subject, facts: FindingFacts | None) -> Decision:
    """Audytor, RM i zarząd widzą wszystkie ustalenia; pracownik – te, w których odpowiada za działanie."""
    if subject.role == A:
        return deny(NO_BUSINESS_DATA)
    if subject.role in (RM, B, AUD) or facts is None:
        return allow("role")
    return holds(subject, ASSIGNEE, facts.action_owner_id) or deny("Nie znaleziono ustalenia", hide=True)


def report_finding(subject: Subject, facts: FindingFacts | None) -> Decision:
    """Wykonanie działania zgłasza odpowiedzialny (albo jego zastępca) lub Risk Manager."""
    if subject.role == RM:
        return allow("role")
    if subject.role != EMP:
        return business(RM, EMP)(subject, facts)
    if facts is None:
        return allow(ASSIGNEE)
    return holds(subject, ASSIGNEE, facts.action_owner_id) or deny(
        "Wykonanie zgłasza osoba odpowiedzialna za działanie korygujące albo Risk Manager"
    )


def review_finding(subject: Subject, facts: FindingFacts | None) -> Decision:
    """Zamknięcie i odrzucenie wykonania: audytor inny niż zgłaszający – bez wyjątku (także jedyny audytor)."""
    if subject.role != AUD:
        return business(AUD)(subject, facts)
    if facts is not None and facts.reported_by_id == subject.id:
        return deny("Ustalenie zamyka audytor inny niż zgłaszający – bez wyjątku")
    return allow("role")


# ───────────────────────────── Deklaracja stosowania ─────────────────────────────
def decide_soa(subject: Subject, facts: SoaFacts | None) -> Decision:
    """Zatwierdza zarząd; nikt nie zatwierdza wersji, którą sam przygotował albo wysłał (np. po zmianie roli)."""
    if subject.role != B:
        return business(B)(subject, facts)
    if facts is not None and subject.id in (facts.created_by_id, facts.submitted_by_id):
        return deny("Nikt nie zatwierdza deklaracji, którą sam przygotował – decyduje inny członek zarządu")
    return allow("role")


# ───────────────────────────── Zastępstwa ─────────────────────────────
def read_delegation(subject: Subject, facts: DelegationFacts | None) -> Decision:
    """RM, zarząd i audytor widzą wszystkie zastępstwa; pozostali – te, w których są stroną."""
    if subject.role == A:
        return deny(NO_BUSINESS_DATA)
    if subject.role in (RM, B, AUD) or facts is None:
        return allow("role")
    if subject.id in (facts.delegator_id, facts.delegate_id):
        return allow("party")
    return deny("Nie znaleziono zastępstwa", hide=True)


def create_delegation(subject: Subject, facts: DelegationFacts | None) -> Decision:
    """Zastępstwo ustawia osoba zastępowana albo Risk Manager (np. nagła nieobecność). Role się nie delegują."""
    if subject.role == A:
        return deny(NO_BUSINESS_DATA)
    if subject.role not in (RM, EMP, B):
        return deny("Zastępstwo ustawia osoba zastępowana albo Risk Manager")
    if facts is None or facts.delegator_id == subject.id:
        return allow("self")
    if subject.role == RM:
        return allow("role")
    return deny("Zastępstwo ustawiasz tylko dla siebie. Za inną osobę ustawia je Risk Manager")


def revoke_delegation(subject: Subject, facts: DelegationFacts | None) -> Decision:
    """Odwołuje osoba zastępowana, autor zastępstwa albo Risk Manager."""
    if subject.role == A:
        return deny(NO_BUSINESS_DATA)
    if subject.role not in (RM, EMP, B):
        return deny("Zastępstwo odwołuje osoba zastępowana, jego autor albo Risk Manager")
    if subject.role == RM:
        return allow("role")
    if facts is None or subject.id in (facts.delegator_id, facts.created_by_id):
        return allow("self")
    return deny("Zastępstwo odwołuje osoba zastępowana, jego autor albo Risk Manager")


# ───────────────────────────── Role ─────────────────────────────
def grant_role(subject: Subject, facts: RoleGrantFacts | None) -> Decision:
    """Bezpośrednie nadanie roli (konto albo zmiana roli). Role uprzywilejowane tylko przez wniosek."""
    if subject.role != A:
        return _denied(A)
    if facts is not None and facts.role in PRIVILEGED_ROLES:
        if facts.reactivation:
            # Bez tej reguły admin mógłby przywrócić dawne konto administratora (np. własne drugie) bez zgody zarządu.
            return deny(
                f"Konto z rolą „{ROLE_LABEL[facts.role]}” przywraca się jako Pracownik. "
                "Rolę nadaje ponownie wniosek zatwierdzany przez członka zarządu"
            )
        return deny(
            f"Rolę „{ROLE_LABEL[facts.role]}” nadaje się przez wniosek zatwierdzany przez członka zarządu. "
            "Utwórz konto z rolą Pracownik i złóż wniosek o rolę"
        )
    return allow("role")


def request_role(subject: Subject, facts: RoleRequestFacts | None) -> Decision:
    if subject.role != A:
        return _denied(A)
    if facts is not None and facts.target_id == subject.id:
        return deny("Nie możesz składać wniosku o zmianę własnej roli")
    return allow("role")


# ───────────────────────────── Rozdział obowiązków ─────────────────────────────
# Nikt nie zatwierdza własnej pracy; wyjątki tylko gdy brak drugiej osoby (jedyny RM, jednoosobowy zarząd). Wyjątek nie jest „furtką”: decyzja dozwolona
# jako wyjątek niesie oznaczenie `exception`, które serwis zapisuje przy rekordzie, a audytor widzi w kolejce.
GOVERNANCE_EXCEPTION = "governance"


def decide_own_role_request(subject: Subject, facts: RoleRequestFacts) -> Decision:
    """Członek zarządu rozpatruje wniosek dotyczący jego samego."""
    if facts.other_board_members > 0:
        return deny("Wniosek dotyczący Ciebie rozpatruje inny członek zarządu")
    if not facts.governance_confirmed:
        return deny(
            "Jesteś jedynym członkiem zarządu. Rozpatrzenie wniosku dotyczącego Ciebie wymaga jawnego "
            "potwierdzenia wyjątku governance (governance_exception) i uzasadnienia, np. uchwały wspólników"
        )
    return allow("role", exception=GOVERNANCE_EXCEPTION)


def decide_role_request(subject: Subject, facts: RoleRequestFacts | None) -> Decision:
    if subject.role != Role.BOARD:
        return deny("Wnioski o role uprzywilejowane rozpatruje członek zarządu")
    if facts is None:
        return allow("role")
    if not facts.pending:
        return deny("Wniosek został już rozpatrzony")
    if facts.target_id == subject.id:
        return decide_own_role_request(subject, facts)
    return allow("role")


POLICIES: dict[Action, Rule] = {
    # ── Konta: zarządza administrator; audytor czyta listę kont (kontrola dostępu, A.5.18). ──
    Action.USER_LIST: roles(A, AUD),
    Action.USER_READ: roles(A, AUD),
    Action.USER_CREATE: roles(A),
    Action.USER_UPDATE: roles(A),
    Action.USER_DIRECTORY: roles(*ALL_ROLES),
    Action.USER_GRANT_ROLE: grant_role,
    Action.USER_RESET_CREDENTIALS: roles(A),

    # ── Wnioski o role: składa admin, rozpatruje zarząd (nie admin), czyta też audytor ──
    Action.ROLE_REQUEST_CREATE: request_role,
    Action.ROLE_REQUEST_LIST: roles(A, B, AUD),
    Action.ROLE_REQUEST_APPROVE: decide_role_request,
    Action.ROLE_REQUEST_REJECT: decide_role_request,

    # ── Aktywa ──
    Action.ASSET_LIST: business(*BUSINESS),
    Action.ASSET_LIST_ARCHIVED: business(*ARCHIVE_READERS),
    Action.ASSET_READ: _read_business_object,
    Action.ASSET_CREATE: asset_create,
    Action.ASSET_UPDATE: asset_update,
    Action.ASSET_CHANGE_OWNER: roles(RM),
    # Wycofanie aktywa z ewidencji zmienia obraz ryzyka całej organizacji, więc decyduje Risk Manager.
    Action.ASSET_ARCHIVE: roles(RM),
    Action.ASSET_RESTORE: roles(RM),
    # Zależność zmienia efektywne oceny aktywa wspierającego – decyduje ten, kto może je edytować.
    Action.ASSET_LINK: asset_update,
    Action.ASSET_UNLINK: asset_update,

    # ── Zagrożenia: katalog wspólny dla organizacji, prowadzi go Risk Manager. ──
    Action.THREAT_LIST: business(*BUSINESS),
    Action.THREAT_LIST_ARCHIVED: business(*ARCHIVE_READERS),
    Action.THREAT_READ: _read_business_object,
    Action.THREAT_CREATE: roles(RM),
    Action.THREAT_UPDATE: roles(RM),
    Action.THREAT_ARCHIVE: roles(RM),
    Action.THREAT_RESTORE: roles(RM),

    # ── Ryzyka: RM ocenia i wyznacza właściciela, właściciel ryzyka wybiera strategię (rozdział ról). ──
    Action.RISK_LIST: business(*BUSINESS),
    Action.RISK_READ: read_risk,
    Action.RISK_HISTORY: read_risk,
    Action.RISK_CREATE: risk_create,
    Action.RISK_ASSESS: business(RM),
    Action.RISK_UPDATE: business(RM),
    Action.RISK_ASSIGN_OWNER: business(RM),
    Action.RISK_CHOOSE_TREATMENT: choose_treatment,
    Action.RISK_CLOSE: close_risk,
    Action.RISK_MATRIX: business(*BUSINESS),
    Action.DASHBOARD_READ: business(*BUSINESS),
    # FAIR: szacunek strat to część oceny ryzyka – robi ją Risk Manager, czytają ci, którzy widzą ryzyko.
    Action.FAIR_READ: read_risk,
    Action.FAIR_RUN: business(RM),
    Action.FAIR_SUMMARY: business(*BUSINESS),

    # ── Akceptacja: właściciel w apetycie, zarząd ponad apetytem; nikt nie akceptuje własnego wniosku. ──
    Action.ACCEPTANCE_LIST: business(*BUSINESS),
    Action.ACCEPTANCE_HISTORY: read_risk,
    Action.ACCEPTANCE_REQUEST: request_acceptance,
    Action.ACCEPTANCE_APPROVE: decide_acceptance,
    Action.ACCEPTANCE_REJECT: decide_acceptance,
    Action.ACCEPTANCE_REVOKE: revoke_acceptance,

    # ── Apetyt i progi: wnioskuje Risk Manager, zatwierdza zarząd (ISO 27001 6.1.2 – kryteria akceptacji ryzyka). ──
    Action.RISK_SETTINGS_READ: business(*BUSINESS),
    Action.RISK_SETTINGS_HISTORY: business(*BUSINESS),
    Action.RISK_SETTINGS_PROPOSE: business(RM),
    Action.RISK_SETTINGS_APPROVE: business(B),
    Action.RISK_SETTINGS_REJECT: business(B),

    # ── Plany: tworzy i weryfikuje RM, realizuje wykonawca; nikt nie weryfikuje własnego zadania. ──
    Action.PLAN_LIST: business(*BUSINESS),
    Action.PLAN_READ: read_plan,
    Action.PLAN_HISTORY: read_plan,
    Action.PLAN_CREATE: business(RM),
    Action.PLAN_UPDATE: business(RM),
    Action.PLAN_START: work_on_plan,
    Action.PLAN_SUBMIT: work_on_plan,
    Action.PLAN_VERIFY: review_plan,
    Action.PLAN_REJECT: review_plan,
    # Anulowanie to decyzja o postępowaniu z ryzykiem, a nie ocena własnej pracy – Risk Manager.
    Action.PLAN_CANCEL: business(RM),

    # ── Ustalenia audytowe: zgłasza audytor, działanie wyznacza RM, zamyka inny audytor. ──
    Action.FINDING_LIST: business(*BUSINESS),
    Action.FINDING_READ: read_finding,
    Action.FINDING_CREATE: business(AUD),
    Action.FINDING_PLAN: business(RM),
    Action.FINDING_REPORT: report_finding,
    Action.FINDING_CLOSE: review_finding,
    Action.FINDING_REJECT: review_finding,

    # ── Zastępstwa: przekazują odpowiedzialności na czas nieobecności, nie role. ──
    Action.DELEGATION_LIST: read_delegation,
    Action.DELEGATION_CREATE: create_delegation,
    Action.DELEGATION_REVOKE: revoke_delegation,

    # ── Audit log: niezależność audytu (ISO 27001 9.2) – pełny dziennik czyta wyłącznie audytor. ──
    Action.AUDIT_READ: roles(AUD),
    Action.AUDIT_READ_OWN: roles(EMP, AUD),
    # Weryfikacja integralności to część niezależnej kontroli – tylko audytor.
    Action.AUDIT_VERIFY: roles(AUD),
    Action.AUDIT_CHECKPOINT_LIST: roles(AUD),
    Action.AUDIT_CHECKPOINT_DOWNLOAD: roles(AUD),

    # ── Komponenty aktywa (A.8.8 – podatności techniczne): opis aktywa, więc te same reguły co jego edycja. ──
    Action.COMPONENT_LIST: _read_business_object,
    Action.COMPONENT_ADD: asset_update,
    Action.COMPONENT_UPDATE: asset_update,
    Action.COMPONENT_REMOVE: asset_update,
    # Zapytanie do usługi zewnętrznej na żądanie – Risk Manager; codziennie i tak sprawdza zadanie w tle.
    Action.VULN_SCAN: business(RM),

    # ── Deklaracja stosowania (ISO 27001 6.1.3 d): prowadzi RM, zatwierdza zarząd, audytor czyta. ──
    Action.SOA_LIST: business(RM, B, AUD),
    Action.SOA_READ: business(RM, B, AUD),
    Action.SOA_CREATE_DRAFT: business(RM),
    Action.SOA_UPDATE_ENTRY: business(RM),
    Action.SOA_SUBMIT: business(RM),
    Action.SOA_APPROVE: decide_soa,
    Action.SOA_REJECT: decide_soa,

    # ── Raporty: dla tych, którzy odpowiadają za cały obraz ryzyka albo go oceniają (RM, zarząd, audytor). ──
    Action.REPORT_RISK_REGISTER: business(RM, B, AUD),
    Action.REPORT_SOA: business(RM, B, AUD),
    Action.REPORT_ASSET_REGISTER: business(RM, B, AUD),
}
