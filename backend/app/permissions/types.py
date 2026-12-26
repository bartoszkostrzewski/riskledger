"""Słownik silnika uprawnień: akcje, fakty o obiektach i wynik decyzji (same definicje, bez logiki).

Fakty ładuje serwis z bazy; silnik ich nie pobiera.
"""
import enum
from dataclasses import dataclass

from app.identity.roles import Role


# ───────────────────────────── Akcje ─────────────────────────────
class Action(str, enum.Enum):
    """Operacje podlegające autoryzacji. Wartość trafia do pola `can` w odpowiedziach API."""

    # Konta
    USER_LIST = "user_list"
    USER_READ = "user_read"
    USER_CREATE = "user_create"
    USER_UPDATE = "user_update"
    USER_DIRECTORY = "user_directory"   # imię, nazwisko i rola – do wyboru właściciela lub wykonawcy
    USER_GRANT_ROLE = "user_grant_role"   # nadanie roli bezpośrednio (bez wniosku)
    USER_RESET_CREDENTIALS = "user_reset_credentials"   # link do zmiany hasła / nowe TOTP (Keycloak)

    # Wnioski o role uprzywilejowane
    ROLE_REQUEST_CREATE = "role_request_create"
    ROLE_REQUEST_LIST = "role_request_list"
    ROLE_REQUEST_APPROVE = "role_request_approve"
    ROLE_REQUEST_REJECT = "role_request_reject"

    # Aktywa
    ASSET_LIST = "asset_list"
    ASSET_LIST_ARCHIVED = "asset_list_archived"
    ASSET_READ = "asset_read"
    ASSET_CREATE = "asset_create"
    ASSET_UPDATE = "asset_update"
    ASSET_CHANGE_OWNER = "asset_change_owner"
    ASSET_ARCHIVE = "asset_archive"
    ASSET_RESTORE = "asset_restore"
    ASSET_LINK = "asset_link"                # zależności: aktywo wspiera aktywa podstawowe (dziedziczenie CIA)
    ASSET_UNLINK = "asset_unlink"

    # Zagrożenia
    THREAT_LIST = "threat_list"
    THREAT_LIST_ARCHIVED = "threat_list_archived"
    THREAT_READ = "threat_read"
    THREAT_CREATE = "threat_create"
    THREAT_UPDATE = "threat_update"
    THREAT_ARCHIVE = "threat_archive"
    THREAT_RESTORE = "threat_restore"

    # Ryzyka
    RISK_LIST = "risk_list"
    RISK_READ = "risk_read"
    RISK_HISTORY = "risk_history"                    # historia ocen
    RISK_CREATE = "risk_create"                      # zgłoszenie (właściciel aktywa) albo rejestracja (RM)
    RISK_ASSESS = "risk_assess"                      # ocena P×S nieodłączna i szczątkowa
    RISK_UPDATE = "risk_update"                      # opis, podatność, proponowana strategia
    RISK_ASSIGN_OWNER = "risk_assign_owner"
    RISK_CHOOSE_TREATMENT = "risk_choose_treatment"  # decyzja właściciela ryzyka
    RISK_CLOSE = "risk_close"                        # przestało istnieć (RM) albo zredukowane (właściciel ryzyka)
    RISK_MATRIX = "risk_matrix"                      # macierz 5×5 (liczy tylko widoczne ryzyka)
    DASHBOARD_READ = "dashboard_read"                # liczniki dla paneli (jw.)

    # Analiza ilościowa FAIR (Monte Carlo, PLN)
    FAIR_READ = "fair_read"          # historia analiz ryzyka (kto widzi ryzyko)
    FAIR_RUN = "fair_run"            # nowa analiza (Risk Manager)
    FAIR_SUMMARY = "fair_summary"    # łączna ekspozycja w PLN do paneli

    # Akceptacja ryzyka
    ACCEPTANCE_LIST = "acceptance_list"           # kolejki: wnioski do zarządu, przeglądy, wyjątki
    ACCEPTANCE_HISTORY = "acceptance_history"     # akceptacje konkretnego ryzyka
    ACCEPTANCE_REQUEST = "acceptance_request"     # właściciel ryzyka: decyzja w apetycie albo wniosek ponad nim
    ACCEPTANCE_APPROVE = "acceptance_approve"     # zarząd: akceptacja ponad apetytem
    ACCEPTANCE_REJECT = "acceptance_reject"
    ACCEPTANCE_REVOKE = "acceptance_revoke"       # akceptujący albo zarząd

    # Apetyt na ryzyko i progi poziomów (wersjonowane)
    RISK_SETTINGS_READ = "risk_settings_read"         # obowiązująca wersja
    RISK_SETTINGS_HISTORY = "risk_settings_history"   # wszystkie wersje i wnioski
    RISK_SETTINGS_PROPOSE = "risk_settings_propose"
    RISK_SETTINGS_APPROVE = "risk_settings_approve"
    RISK_SETTINGS_REJECT = "risk_settings_reject"

    # Plany mitygacji (zadania)
    PLAN_LIST = "plan_list"
    PLAN_READ = "plan_read"
    PLAN_HISTORY = "plan_history"     # zgłoszenia wykonania i decyzje
    PLAN_CREATE = "plan_create"
    PLAN_UPDATE = "plan_update"       # tytuł, kontrola, wykonawca, termin
    PLAN_START = "plan_start"
    PLAN_SUBMIT = "plan_submit"       # zgłoszenie wykonania z dowodem
    PLAN_VERIFY = "plan_verify"
    PLAN_REJECT = "plan_reject"
    PLAN_CANCEL = "plan_cancel"       # anulowanie niezakończonego zadania z uzasadnieniem

    # Zastępstwa (odpowiedzialności, nie role)
    DELEGATION_LIST = "delegation_list"
    DELEGATION_CREATE = "delegation_create"
    DELEGATION_REVOKE = "delegation_revoke"

    # Ustalenia audytowe
    FINDING_LIST = "finding_list"
    FINDING_READ = "finding_read"
    FINDING_CREATE = "finding_create"        # audytor
    FINDING_PLAN = "finding_plan"            # Risk Manager: działanie korygujące, odpowiedzialny, termin
    FINDING_REPORT = "finding_report"        # odpowiedzialny (albo zastępca) lub RM: wykonanie
    FINDING_CLOSE = "finding_close"          # audytor inny niż zgłaszający
    FINDING_REJECT = "finding_reject"        # jw. – odrzucenie wykonania

    # Audit log
    AUDIT_READ = "audit_read"          # cały dziennik (audytor)
    AUDIT_READ_OWN = "audit_read_own"   # wyłącznie własne działania
    AUDIT_VERIFY = "audit_verify"       # sprawdzenie łańcucha hashy (audytor)
    AUDIT_CHECKPOINT_LIST = "audit_checkpoint_list"           # zapisane punkty kontrolne ze znacznikiem czasu
    AUDIT_CHECKPOINT_DOWNLOAD = "audit_checkpoint_download"   # plik punktu (.json) i odpowiedź TSA (.tsr)

    # Komponenty aktywów (pakiety oprogramowania) i ich podatności z OSV.dev
    COMPONENT_LIST = "component_list"        # pakiety aktywa z wykrytymi podatnościami
    COMPONENT_ADD = "component_add"
    COMPONENT_UPDATE = "component_update"    # zmiana wersji (np. po aktualizacji)
    COMPONENT_REMOVE = "component_remove"
    VULN_SCAN = "vuln_scan"                  # „sprawdź teraz” w OSV.dev (poza zadaniem w tle)

    # Deklaracja stosowania (SoA): prowadzi Risk Manager, zatwierdza zarząd
    SOA_LIST = "soa_list"                  # wersje deklaracji
    SOA_READ = "soa_read"                  # wersja z pozycjami i powiązanymi ryzykami
    SOA_CREATE_DRAFT = "soa_create_draft"  # nowa wersja robocza (kopia ostatniej)
    SOA_UPDATE_ENTRY = "soa_update_entry"  # zmiana pozycji w wersji roboczej
    SOA_SUBMIT = "soa_submit"              # wysłanie wersji do zatwierdzenia
    SOA_APPROVE = "soa_approve"
    SOA_REJECT = "soa_reject"

    # Raporty PDF (zawartość jak w API: tylko to, co pytający może zobaczyć)
    REPORT_RISK_REGISTER = "report_risk_register"
    REPORT_SOA = "report_soa"
    REPORT_ASSET_REGISTER = "report_asset_register"   # rejestr aktywów (PDF, CSV)


# ───────────────────────────── Fakty ─────────────────────────────
@dataclass(frozen=True)
class Subject:
    """Kto pyta. Rola i aktywność pochodzą z bazy z bieżącego żądania, nie z tokenu.

    substitutes: aktywne zastępstwa pytającego jako pary (odpowiedzialność, id osoby zastępowanej),
    np. ("risk_owner", 7). Tylko bezpośrednie – zastępstwo nie przechodzi dalej.
    """
    id: int
    role: Role
    is_active: bool = True
    substitutes: frozenset[tuple[str, int]] = frozenset()


@dataclass(frozen=True)
class AssetFacts:
    owner_id: int | None
    archived: bool = False


@dataclass(frozen=True)
class ThreatFacts:
    archived: bool = False


@dataclass(frozen=True)
class RiskFacts:
    """Ryzyko z perspektywy uprawnień: odpowiedzialności wynikają z aktywa i z samego ryzyka."""
    asset_owner_id: int | None
    risk_owner_id: int | None = None
    close_reason: str | None = None   # przy zamknięciu: od powodu zależy, kto może je wykonać


@dataclass(frozen=True)
class AcceptanceFacts:
    """Akceptacja ryzyka: właściciel ryzyka, kto zdecydował i stan zarządu (wyjątek governance)."""
    risk_owner_id: int | None
    decided_by_id: int | None = None
    # Liczba INNYCH aktywnych członków zarządu – potrzebna do wyjątku jednoosobowego zarządu.
    other_board_members: int = 1
    governance_confirmed: bool = False


@dataclass(frozen=True)
class FindingFacts:
    reported_by_id: int
    action_owner_id: int | None = None


@dataclass(frozen=True)
class DelegationFacts:
    delegator_id: int
    delegate_id: int
    created_by_id: int | None = None


@dataclass(frozen=True)
class PlanFacts:
    """Plan mitygacji: wykonawca oraz odpowiedzialności z ryzyka, którego dotyczy."""
    responsible_id: int | None
    risk_owner_id: int | None = None
    asset_owner_id: int | None = None
    # Liczba INNYCH aktywnych Risk Managerów – potrzebna do wyjątku no_independent_review.
    other_risk_managers: int = 1


@dataclass(frozen=True)
class UserFacts:
    id: int
    role: Role
    is_active: bool = True


@dataclass(frozen=True)
class RoleGrantFacts:
    """Nadanie roli `role` osobie `target_id` (tworzenie konta, zmiana roli albo ponowna aktywacja konta)."""
    target_id: int | None
    role: Role
    # Aktywacja wyłączonego konta też przywraca jego rolę – to nadanie roli, a nie tylko zmiana statusu.
    reactivation: bool = False


@dataclass(frozen=True)
class RoleRequestFacts:
    target_id: int
    requested_role: Role
    pending: bool = True
    # Liczba INNYCH aktywnych członków zarządu – potrzebna do wyjątku jednoosobowego zarządu.
    other_board_members: int = 1
    governance_confirmed: bool = False


@dataclass(frozen=True)
class SoaFacts:
    """Kto przygotował i kto wysłał wersję deklaracji (nie może jej zatwierdzić)."""
    created_by_id: int
    submitted_by_id: int | None = None


Facts = (
    AssetFacts | ThreatFacts | RiskFacts | AcceptanceFacts | PlanFacts | DelegationFacts | FindingFacts | UserFacts
    | RoleGrantFacts | RoleRequestFacts | SoaFacts
)


# ───────────────────────────── Decyzja ─────────────────────────────
@dataclass(frozen=True)
class Decision:
    """Wynik autoryzacji.

    basis: podstawa uprawnienia (np. "role", "asset_owner", "delegate"), zapisywana przy decyzjach.
    on_behalf_of: przy zastępstwie – id osoby zastępowanej (decyzja zapisuje, w czyim imieniu).
    hide: odmowa ma wyglądać jak brak obiektu (404), żeby nie zdradzać jego istnienia.
    exception: oznaczenie wyjątku od rozdziału obowiązków, widoczne dla audytora.
    """
    allowed: bool
    reason: str = ""
    basis: str | None = None
    hide: bool = False
    exception: str | None = None
    on_behalf_of: int | None = None

    def __bool__(self) -> bool:
        return self.allowed


def allow(basis: str = "role", *, exception: str | None = None, on_behalf_of: int | None = None) -> Decision:
    return Decision(True, basis=basis, exception=exception, on_behalf_of=on_behalf_of)


def deny(reason: str, *, hide: bool = False) -> Decision:
    return Decision(False, reason=reason, hide=hide)
