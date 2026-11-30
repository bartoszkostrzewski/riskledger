// Typy API. Wszystko, co ma endpoint, pochodzi z OpenAPI backendu (schema.d.ts, `npm run gen:api`),
// więc zmiana w API od razu pokazuje się jako błąd typów zamiast cichej rozbieżności.
// Wartości enumów są takie jak w API ("hardware"), a nie nazwy z bazy ("HARDWARE").
import type { components, operations } from "./schema";

type Schemas = components["schemas"];
/** Dozwolone wartości `sort` endpointu listy (z `-` malejąco). */
type SortOf<Op extends keyof operations> = operations[Op]["parameters"]["query"] extends infer Q
  ? Q extends { sort?: infer S } ? NonNullable<S> : never : never;

export type AssetSort = SortOf<"list_assets_api_v1_assets_get">;
export type ThreatSort = SortOf<"list_threats_api_v1_threats_get">;
export type RiskSort = SortOf<"list_risks_api_v1_risks_get">;
export type PlanSort = SortOf<"list_plans_api_v1_plans_get">;

// ───────────────────────────── Z OpenAPI ─────────────────────────────
export type Role = Schemas["Role"];
export type AssetType = Schemas["AssetType"];
export type AssetCreate = Schemas["AssetCreate"];
export type AssetUpdate = Schemas["AssetUpdate"];
export type Classification = Schemas["Classification"];
export type ThreatSource = Schemas["ThreatSource"];
export type ThreatCreate = Schemas["ThreatCreate"];
export type ThreatUpdate = Schemas["ThreatUpdate"];
export type AuditAction = Schemas["AuditAction"];
export type RoleRequestStatus = Schemas["RoleRequestStatus"];

export type User = Schemas["UserRead"];
export type UserCreate = Schemas["UserCreate"];
export type UserUpdate = Schemas["UserUpdate"];
/** Katalog osób (bez e-maili) – dostępny dla każdego zalogowanego. */
export type DirectoryEntry = Schemas["UserDirectoryEntry"];
/** Zalogowana osoba: konto + `abilities` (operacje bez konkretnego obiektu, np. dodanie aktywa). */
export type Me = Schemas["MeRead"];
export type Responsibility = Schemas["Responsibility"];

export type Asset = Schemas["AssetRead"];
export type Threat = Schemas["ThreatRead"];

/** Wpis audit logu: `changes` to diff pól { pole: { old, new } }. */
export type AuditLogEntry = Schemas["AuditLogRead"];
/** Wynik GET /api/v1/audit-log/verify: przeliczenie łańcucha hashy od pierwszego wpisu. */
export type AuditVerifyResult = Schemas["AuditVerifyRead"];

/** Wniosek o rolę uprzywilejowaną: składa admin, rozpatruje członek zarządu. */
export type RoleRequest = Schemas["RoleRequestRead"];

/**
 * Pole `can` z API: co bieżący użytkownik może zrobić z obiektem (np. { edit: true, archive: false }).
 * To wskazówka dla UI – liczona przez ten sam silnik co autoryzacja, ale zapis i tak sprawdza API.
 */
export type Can = NonNullable<User["can"]>;

/** Ryzyko z bieżącą oceną (kopia ostatniego wpisu historii); `score` i `level` są null przed oceną. */
export type Risk = Schemas["RiskRead"];
export type RiskCreate = Schemas["RiskCreate"];
export type RiskUpdate = Schemas["RiskUpdate"];
export type RiskStatus = Schemas["RiskStatus"];
export type TreatmentStrategy = Schemas["TreatmentStrategy"];
export type RiskLevel = Schemas["AssessmentRead"]["level"];
/** Wpis historii ocen. */
export type Assessment = Schemas["AssessmentRead"];
export type AssessmentCreate = Schemas["AssessmentCreate"];

/** Plan mitygacji (zadanie). `overdue` liczy backend z terminu. */
export type MitigationPlan = Schemas["PlanRead"];
export type PlanCreate = Schemas["PlanCreate"];
export type PlanUpdate = Schemas["PlanUpdate"];
export type PlanStatus = Schemas["PlanStatus"];
/** Zgłoszenie wykonania z decyzją weryfikującego. */
export type Submission = Schemas["SubmissionRead"];
/** Kontrola ISO/IEC 27001:2022 Annex A (dane referencyjne). */
export type AnnexAControl = Schemas["AnnexAControlRead"];

/** Wersja apetytu na ryzyko i progów poziomów (obowiązująca, oczekująca albo odrzucona). */
export type RiskSettings = Schemas["SettingsRead"];
export type SettingsProposal = Schemas["SettingsProposal"];
export type CloseReason = Schemas["CloseReason"];
/** Decyzja o akceptacji ryzyka (z wynikiem i apetytem z chwili wniosku). `status` uwzględnia termin ważności. */
export type Acceptance = Schemas["AcceptanceRead"];
export type AcceptanceStatus = Schemas["AcceptanceStatus"];
/** Macierz 5×5 z API: komórki z poziomem, apetytem i liczbą widocznych otwartych ryzyk. */
export type RiskMatrix = Schemas["MatrixRead"];
/** Liczniki dla paneli (z danych widocznych dla zalogowanej osoby). */
export type DashboardSummary = Schemas["DashboardSummary"];
/** Zastępstwo: zastępca przejmuje wybrane odpowiedzialności na czas od–do (status liczy API z dat). */
export type Delegation = Schemas["DelegationRead"];
export type DelegationCreate = Schemas["DelegationCreate"];
/** Ustalenie audytowe z działaniem korygującym; `conflict_of_interest` tylko dla audytora. */
export type Finding = Schemas["FindingRead"];
export type FindingCreate = Schemas["FindingCreate"];
export type FindingClassification = Schemas["FindingClassification"];
export type FindingStatus = Schemas["FindingStatus"];
/** Wersja deklaracji stosowania (SoA): status, liczniki, `can`; szczegóły zawierają 93 pozycje Annex A. */
export type SoaVersion = Schemas["SoaVersionRead"];
export type SoaVersionDetail = Schemas["SoaVersionDetail"];
export type SoaEntry = Schemas["EntryRead"];
export type SoaEntryUpdate = Schemas["EntryUpdate"];
export type SoaStatus = Schemas["SoaStatus"];
export type Implementation = Schemas["Implementation"];
/** Pakiet aktywa typu oprogramowanie z podatnościami z ostatniego sprawdzenia w OSV.dev. */
export type AssetComponent = Schemas["ComponentRead"];
export type ComponentCreate = Schemas["ComponentCreate"];
export type Ecosystem = Schemas["ComponentCreate"]["ecosystem"];
export type PackageVulnerability = Schemas["VulnerabilityRead"];
/** Analiza FAIR (Monte Carlo) ryzyka: szacunki w PLN, ziarno i wynik z krzywą przekroczenia strat. */
export type FairAssessment = Schemas["FairRead"];
export type FairCreate = Schemas["FairCreate"];
/** Łączna ekspozycja w PLN (suma ALE) i największe ryzyka – do panelu zarządu. */
export type FairSummary = Schemas["FairSummary"];
