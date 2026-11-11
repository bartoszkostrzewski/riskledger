// Typy API. Wszystko, co ma endpoint, pochodzi z OpenAPI backendu (schema.d.ts, `npm run gen:api`),
// więc zmiana w API od razu pokazuje się jako błąd typów zamiast cichej rozbieżności.
// Wartości enumów są takie jak w API ("hardware"), a nie nazwy z bazy ("HARDWARE").
import type { components } from "./schema";

type Schemas = components["schemas"];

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

// ───────────────────────────── Ręczne (brak API) ─────────────────────────────
// Ryzyka i plany nie mają jeszcze endpointów; po ich dodaniu te typy też przejdą na schema.d.ts.
export type RiskStatus = "identified" | "assessed" | "treating" | "accepted" | "closed";
export type TreatmentStrategy = "mitigate" | "accept" | "transfer" | "avoid";
export type PlanStatus = "planned" | "in_progress" | "done" | "overdue";
export type RiskLevel = "low" | "medium" | "high" | "critical";

export interface Risk {
  id: number;
  asset_id: number;
  threat_id: number;
  vulnerability: string | null;
  likelihood: number;
  impact: number;
  residual_likelihood: number | null;
  residual_impact: number | null;
  treatment: TreatmentStrategy | null;
  status: RiskStatus;
  risk_owner_id: number | null;
  score: number;
  residual_score: number | null;
  level: RiskLevel;
}

export interface MitigationPlan {
  id: number;
  risk_id: number;
  title: string;
  annex_a_control: string | null;
  status: PlanStatus;
  responsible_id: number | null;
  due_date: string | null;
  completed_at: string | null;
}
