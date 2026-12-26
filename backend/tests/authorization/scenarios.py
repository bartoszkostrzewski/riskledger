"""Macierz uprawnień jako DANE: (akcja, podstawa, stan obiektu) → role, którym wolno.

Z tej tabeli pytest generuje scenariusze dla KAŻDEJ roli: role spoza zbioru dostają DENY.
Zmiana reguły dostępu = świadoma zmiana w tym pliku (widoczna w diffie i w przeglądzie).

basis:
  "none"        – użytkownik nie ma odpowiedzialności za obiekt (np. cudze aktywo)
  "asset_owner" – użytkownik jest właścicielem aktywa
  "risk_owner"  – użytkownik jest właścicielem ryzyka (aktywo należy do kogoś innego)
  "assignee"    – użytkownik jest wykonawcą zadania (w świecie testowym jest też drugi Risk Manager)
  "delegator"   – użytkownik jest osobą zastępowaną (zastępstwa)
  "delegate"    – użytkownik ma aktywne zastępstwo osoby odpowiedzialnej (ryzyko i zadanie należą do niej)
  "reporter"    – użytkownik zgłosił ustalenie audytowe
  "action_owner" – użytkownik odpowiada za działanie korygujące do ustalenia
  "soa_author"   – użytkownik przygotował i wysłał wersję deklaracji stosowania (np. przed zmianą roli)
  "privileged_role" – nadanie roli uprzywilejowanej (Administrator, Risk Manager, Zarząd, Audytor) bez wniosku
  "own_request"   – wniosek o rolę dotyczy samego rozpatrującego (jedyny członek zarządu, bez wyjątku governance)
state:
  "active" / "archived"
hidden_from:
  role, dla których obiekt jest poza zakresem odczytu: API odpowiada 404, żeby nie zdradzać jego istnienia
"""
from dataclasses import dataclass

from app.identity.roles import Role
from app.permissions import Action

A, RM, EMP, B, AUD = Role.ADMIN, Role.RISK_MANAGER, Role.EMPLOYEE, Role.BOARD, Role.AUDITOR
ALL = frozenset(Role)
BUSINESS = (RM, EMP, B, AUD)
ARCHIVE_READERS = (RM, B, AUD)
# Rola „zwykłego” właściciela aktywa w świecie testowym (inne konto niż pytające).
OWNER_ROLE = EMP


@dataclass(frozen=True)
class Rule:
    action: Action
    allowed: frozenset[Role]
    basis: str = "none"
    state: str = "active"
    hidden_from: frozenset[Role] = frozenset()


def r(action: Action, *allowed: Role, basis: str = "none", state: str = "active",
      hidden_from: tuple[Role, ...] = ()) -> Rule:
    return Rule(action, frozenset(allowed), basis, state, frozenset(hidden_from))


RULES: list[Rule] = [
    # ── Konta: admin zarządza, audytor czyta; katalog osób dla wszystkich ──
    r(Action.USER_LIST, A, AUD),
    r(Action.USER_READ, A, AUD),
    r(Action.USER_CREATE, A),
    r(Action.USER_UPDATE, A),
    r(Action.USER_DIRECTORY, *ALL),
    r(Action.USER_GRANT_ROLE, A),                          # tylko Pracownik: od razu
    r(Action.USER_GRANT_ROLE, basis="privileged_role"),    # nikt: tylko przez wniosek (także Administrator)
    r(Action.USER_RESET_CREDENTIALS, A),

    # ── Wnioski o role: składa admin, rozpatruje zarząd; nikt nie rozpatruje własnego ──
    r(Action.ROLE_REQUEST_CREATE, A),
    r(Action.ROLE_REQUEST_LIST, A, B, AUD),
    r(Action.ROLE_REQUEST_APPROVE, B),
    r(Action.ROLE_REQUEST_APPROVE, basis="own_request"),
    r(Action.ROLE_REQUEST_REJECT, B),
    r(Action.ROLE_REQUEST_REJECT, basis="own_request"),

    # ── Aktywa: admin bez danych biznesowych; archiwum bez pracownika ──
    r(Action.ASSET_LIST, *BUSINESS),
    r(Action.ASSET_LIST_ARCHIVED, *ARCHIVE_READERS),
    r(Action.ASSET_READ, *BUSINESS),
    r(Action.ASSET_READ, *BUSINESS, basis="asset_owner"),
    r(Action.ASSET_READ, *ARCHIVE_READERS, state="archived", hidden_from=(EMP,)),
    r(Action.ASSET_READ, *ARCHIVE_READERS, basis="asset_owner", state="archived", hidden_from=(EMP,)),
    r(Action.ASSET_CREATE, RM),                              # na kogoś innego
    r(Action.ASSET_CREATE, RM, EMP, basis="asset_owner"),    # na siebie
    r(Action.ASSET_UPDATE, RM),
    r(Action.ASSET_UPDATE, RM, EMP, basis="asset_owner"),
    r(Action.ASSET_CHANGE_OWNER, RM),
    r(Action.ASSET_CHANGE_OWNER, RM, basis="asset_owner"),   # właściciel nie przekazuje aktywa sam
    r(Action.ASSET_ARCHIVE, RM),
    r(Action.ASSET_ARCHIVE, RM, basis="asset_owner"),        # właściciel nie archiwizuje
    # Pracownik nie przywraca niczego: 403 na poziomie roli, niezależnie od id (nie zdradza istnienia).
    r(Action.ASSET_RESTORE, RM, state="archived"),
    r(Action.ASSET_RESTORE, RM, basis="asset_owner", state="archived"),
    r(Action.ASSET_LINK, RM),
    r(Action.ASSET_LINK, RM, EMP, basis="asset_owner"),
    r(Action.ASSET_UNLINK, RM),
    r(Action.ASSET_UNLINK, RM, EMP, basis="asset_owner"),

    # ── Zagrożenia: katalog prowadzi Risk Manager ──
    r(Action.THREAT_LIST, *BUSINESS),
    r(Action.THREAT_LIST_ARCHIVED, *ARCHIVE_READERS),
    r(Action.THREAT_READ, *BUSINESS),
    r(Action.THREAT_READ, *ARCHIVE_READERS, state="archived", hidden_from=(EMP,)),
    r(Action.THREAT_CREATE, RM),
    r(Action.THREAT_UPDATE, RM),
    r(Action.THREAT_ARCHIVE, RM),
    r(Action.THREAT_RESTORE, RM, state="archived"),

    # ── Ryzyka: RM ocenia i wyznacza właściciela, właściciel ryzyka wybiera strategię; pracownik widzi tylko swoje ──
    r(Action.RISK_LIST, *BUSINESS),
    r(Action.RISK_MATRIX, *BUSINESS),                         # liczby tylko z widocznych ryzyk
    r(Action.DASHBOARD_READ, *BUSINESS),
    # ── FAIR: czyta ten, kto widzi ryzyko; analizuje Risk Manager (właściciel ryzyka tylko czyta) ──
    r(Action.FAIR_READ, RM, B, AUD, hidden_from=(EMP,)),
    r(Action.FAIR_READ, *BUSINESS, basis="risk_owner"),
    r(Action.FAIR_RUN, RM),
    r(Action.FAIR_RUN, RM, basis="risk_owner"),
    r(Action.FAIR_SUMMARY, *BUSINESS),
    r(Action.RISK_READ, RM, B, AUD, hidden_from=(EMP,)),
    r(Action.RISK_READ, *BUSINESS, basis="asset_owner"),
    r(Action.RISK_READ, *BUSINESS, basis="risk_owner"),
    r(Action.RISK_HISTORY, RM, B, AUD, hidden_from=(EMP,)),
    r(Action.RISK_HISTORY, *BUSINESS, basis="risk_owner"),
    r(Action.RISK_CREATE, RM),                                # na cudzym aktywie
    r(Action.RISK_CREATE, RM, EMP, basis="asset_owner"),      # zgłoszenie na własnym aktywie
    # Pracownik nie ocenia ani nie edytuje żadnego ryzyka: 403 na poziomie roli, niezależnie od id.
    r(Action.RISK_ASSESS, RM),
    r(Action.RISK_ASSESS, RM, basis="risk_owner"),            # właściciel ryzyka go nie ocenia
    r(Action.RISK_UPDATE, RM),
    r(Action.RISK_ASSIGN_OWNER, RM),
    r(Action.RISK_ASSIGN_OWNER, RM, basis="asset_owner"),     # właściciel aktywa nie wyznacza właściciela ryzyka
    r(Action.RISK_CHOOSE_TREATMENT, hidden_from=(EMP,)),      # nikt poza właścicielem ryzyka, także RM
    r(Action.RISK_CHOOSE_TREATMENT, EMP, B, basis="risk_owner"),
    r(Action.RISK_CLOSE, RM, hidden_from=(EMP,)),           # „przestało istnieć”: tylko RM
    r(Action.RISK_CLOSE, EMP, B, basis="risk_owner"),        # „zredukowane”: potwierdza właściciel ryzyka, nie RM

    # ── Akceptacja: właściciel w apetycie, zarząd ponad apetytem; zarząd nie akceptuje własnego ryzyka ──
    r(Action.ACCEPTANCE_LIST, *BUSINESS),
    r(Action.ACCEPTANCE_HISTORY, RM, B, AUD, hidden_from=(EMP,)),
    r(Action.ACCEPTANCE_HISTORY, *BUSINESS, basis="risk_owner"),
    r(Action.ACCEPTANCE_REQUEST, hidden_from=(EMP,)),          # cudze ryzyko: nikt
    r(Action.ACCEPTANCE_REQUEST, EMP, B, basis="risk_owner"),
    r(Action.ACCEPTANCE_APPROVE, B),
    r(Action.ACCEPTANCE_APPROVE, basis="risk_owner"),          # własne ryzyko (bez wyjątku governance): nikt
    r(Action.ACCEPTANCE_REJECT, B),
    r(Action.ACCEPTANCE_REJECT, basis="risk_owner"),
    r(Action.ACCEPTANCE_REVOKE, B, hidden_from=(EMP,)),        # cudzą cofa tylko zarząd
    r(Action.ACCEPTANCE_REVOKE, EMP, B, basis="risk_owner"),   # właściciel cofa akceptację, którą sam wydał

    # ── Apetyt i progi: wnioskuje RM, zatwierdza zarząd; czytają role biznesowe ──
    r(Action.RISK_SETTINGS_READ, *BUSINESS),
    r(Action.RISK_SETTINGS_HISTORY, *BUSINESS),
    r(Action.RISK_SETTINGS_PROPOSE, RM),
    r(Action.RISK_SETTINGS_APPROVE, B),
    r(Action.RISK_SETTINGS_REJECT, B),

    # ── Plany: tworzy i weryfikuje RM, realizuje wykonawca; nikt nie weryfikuje własnego zadania ──
    r(Action.PLAN_LIST, *BUSINESS),
    r(Action.PLAN_READ, RM, B, AUD, hidden_from=(EMP,)),
    r(Action.PLAN_READ, *BUSINESS, basis="assignee"),
    r(Action.PLAN_READ, *BUSINESS, basis="risk_owner"),
    r(Action.PLAN_HISTORY, RM, B, AUD, hidden_from=(EMP,)),
    r(Action.PLAN_HISTORY, *BUSINESS, basis="assignee"),
    r(Action.PLAN_CREATE, RM),
    r(Action.PLAN_UPDATE, RM),
    r(Action.PLAN_START, hidden_from=(EMP,)),                 # cudze zadanie: nikt, także RM
    r(Action.PLAN_START, RM, EMP, basis="assignee"),
    r(Action.PLAN_SUBMIT, hidden_from=(EMP,)),
    r(Action.PLAN_SUBMIT, RM, EMP, basis="assignee"),
    r(Action.PLAN_VERIFY, RM),
    r(Action.PLAN_VERIFY, basis="assignee"),                  # własnego zadania nie weryfikuje (jest inny RM)
    r(Action.PLAN_REJECT, RM),
    r(Action.PLAN_REJECT, basis="assignee"),
    r(Action.PLAN_CANCEL, RM),

    # ── Zastępstwa: ustawia osoba zastępowana albo RM; odwołuje ona, autor albo RM ──
    r(Action.DELEGATION_LIST, *BUSINESS),
    r(Action.DELEGATION_CREATE, RM),                                 # za inną osobę
    r(Action.DELEGATION_CREATE, RM, EMP, B, basis="delegator"),      # za siebie
    r(Action.DELEGATION_REVOKE, RM, hidden_from=(EMP,)),
    r(Action.DELEGATION_REVOKE, RM, EMP, B, basis="delegator"),

    # ── Zastępca (basis „delegate”) działa za osobę zastępowaną; rozdział obowiązków obowiązuje dalej ──
    r(Action.RISK_READ, *BUSINESS, basis="delegate"),
    r(Action.RISK_CHOOSE_TREATMENT, EMP, B, basis="delegate"),
    r(Action.PLAN_START, RM, EMP, basis="delegate"),
    r(Action.PLAN_VERIFY, basis="delegate"),          # zadanie zastępowanej osoby jest jak własne

    # ── Ustalenia audytowe: zgłasza audytor, działanie RM, wykonuje odpowiedzialny, zamyka INNY audytor ──
    r(Action.FINDING_LIST, *BUSINESS),
    r(Action.FINDING_READ, RM, B, AUD, hidden_from=(EMP,)),
    r(Action.FINDING_READ, *BUSINESS, basis="action_owner"),
    r(Action.FINDING_CREATE, AUD),
    r(Action.FINDING_PLAN, RM),
    r(Action.FINDING_REPORT, RM, hidden_from=(EMP,)),
    r(Action.FINDING_REPORT, RM, EMP, basis="action_owner"),
    r(Action.FINDING_CLOSE, AUD),
    r(Action.FINDING_CLOSE, basis="reporter"),         # własnego ustalenia nie zamyka nikt – bez wyjątku
    r(Action.FINDING_REJECT, AUD),
    r(Action.FINDING_REJECT, basis="reporter"),

    # ── Audit log: pełny tylko audytor; pracownik własne działania ──
    r(Action.AUDIT_READ, AUD),
    r(Action.AUDIT_READ_OWN, EMP, AUD),
    r(Action.AUDIT_VERIFY, AUD),
    r(Action.AUDIT_CHECKPOINT_LIST, AUD),
    r(Action.AUDIT_CHECKPOINT_DOWNLOAD, AUD),

    # ── Pakiety aktywa i podatności (OSV.dev): jak edycja aktywa; „sprawdź teraz” – RM ──
    r(Action.COMPONENT_LIST, *BUSINESS),
    r(Action.COMPONENT_LIST, *ARCHIVE_READERS, state="archived", hidden_from=(EMP,)),
    r(Action.COMPONENT_ADD, RM),
    r(Action.COMPONENT_ADD, RM, EMP, basis="asset_owner"),
    r(Action.COMPONENT_UPDATE, RM),
    r(Action.COMPONENT_UPDATE, RM, EMP, basis="asset_owner"),
    r(Action.COMPONENT_REMOVE, RM),
    r(Action.COMPONENT_REMOVE, RM, EMP, basis="asset_owner"),
    r(Action.VULN_SCAN, RM),
    r(Action.VULN_SCAN, RM, basis="asset_owner"),

    # ── Deklaracja stosowania: prowadzi RM, zatwierdza zarząd (nie autor wersji), audytor czyta ──
    r(Action.SOA_LIST, RM, B, AUD),
    r(Action.SOA_READ, RM, B, AUD),
    r(Action.SOA_CREATE_DRAFT, RM),
    r(Action.SOA_UPDATE_ENTRY, RM),
    r(Action.SOA_SUBMIT, RM),
    r(Action.SOA_APPROVE, B),
    r(Action.SOA_REJECT, B),
    r(Action.SOA_APPROVE, basis="soa_author"),
    r(Action.SOA_REJECT, basis="soa_author"),

    # ── Raporty PDF ──
    r(Action.REPORT_RISK_REGISTER, RM, B, AUD),
    r(Action.REPORT_SOA, RM, B, AUD),
    r(Action.REPORT_ASSET_REGISTER, RM, B, AUD),
]


@dataclass(frozen=True)
class Scenario:
    role: Role
    action: Action
    basis: str
    state: str
    allowed: bool
    deny_status: int

    @property
    def id(self) -> str:
        verdict = "ALLOW" if self.allowed else "DENY"
        return f"{self.role.value}-{self.action.value}-{self.basis}-{self.state}-{verdict}"


SCENARIOS: list[Scenario] = [
    Scenario(
        role, rule.action, rule.basis, rule.state,
        allowed=role in rule.allowed,
        deny_status=404 if role in rule.hidden_from else 403,
    )
    for rule in RULES
    for role in Role
]
