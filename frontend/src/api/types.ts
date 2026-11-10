// Ręczne typy odpowiadające schematom API (wartości enumów jak w API, nie nazwy z bazy).
// Docelowo zastąpimy je typami generowanymi z OpenAPI (openapi-typescript).

export type Role = "admin" | "risk_manager" | "employee" | "board" | "auditor";
export type AssetType = "information" | "software" | "hardware" | "service" | "people" | "facility";
export type Classification = "public" | "internal" | "confidential" | "secret";
export type ThreatSource = "human_deliberate" | "human_accidental" | "technical" | "environmental";
export type RiskStatus = "identified" | "assessed" | "treating" | "accepted" | "closed";
export type TreatmentStrategy = "mitigate" | "accept" | "transfer" | "avoid";
export type PlanStatus = "planned" | "in_progress" | "done" | "overdue";
export type RiskLevel = "low" | "medium" | "high" | "critical";

/**
 * Pole `can` z API: co bieżący użytkownik może zrobić z obiektem (np. { edit: true, archive: false }).
 * To wskazówka dla UI – liczona przez ten sam silnik co autoryzacja, ale zapis i tak sprawdza API.
 */
export type Can = Record<string, boolean>;

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  /** Hasło nadał administrator (nowe konto, reset): do czasu zmiany API odrzuca inne operacje. */
  must_change_password?: boolean;
  /** Blokada po serii nieudanych logowań: do tej chwili (ISO); data z przeszłości = blokada wygasła. */
  locked_until?: string | null;
  created_at?: string;
  my_relation?: string[];
  can?: Can;
}

export interface UserCreate {
  email: string;
  full_name: string;
  role: Role;
  password: string;
}

export type UserUpdate = Partial<Pick<UserCreate, "full_name" | "role" | "password">> & { is_active?: boolean };

export interface Asset {
  id: number;
  name: string;
  description: string | null;
  asset_type: AssetType;
  classification: Classification;
  location: string | null;
  confidentiality: number;
  integrity: number;
  availability: number;
  owner_id: number | null;
  criticality: number;
  created_at: string;
  archived_at?: string | null;
  my_relation?: string[];
  can?: Can;
}

export interface Threat {
  id: number;
  code: string | null;
  name: string;
  source: ThreatSource;
  archived_at?: string | null;
  my_relation?: string[];
  can?: Can;
}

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

export type AuditAction =
  | "create" | "update" | "archive" | "restore" | "approve" | "reject"
  | "login" | "login_failed" | "account_locked";

/** Wpis audit logu z API: `changes` to diff pól { pole: { old, new } }. */
export interface AuditLogEntry {
  id: number;
  occurred_at: string;
  actor_id: number | null;
  actor_email: string;
  action: AuditAction;
  entity_type: string;
  entity_id: number;
  changes: Record<string, { old: unknown; new: unknown }>;
  prev_hash: string;
  hash: string;
  hash_version: number;
}

/** Wynik GET /api/v1/audit-log/verify: przeliczenie łańcucha hashy od pierwszego wpisu. */
export interface AuditVerifyResult {
  valid: boolean;
  entries_checked: number;
  last_entry_id: number | null;
  chain_hash: string;
  first_broken_id: number | null;
  reason: string | null;
  checkpoint_matches: boolean | null;
  algorithm: string;
  hash_version: number;
  verified_at: string;
}

/** Katalog osób (bez e-maili) – dostępny dla każdego zalogowanego. */
export interface DirectoryEntry {
  id: number;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export type RoleRequestStatus = "pending" | "approved" | "rejected";

/** Wniosek o rolę uprzywilejowaną: składa admin, rozpatruje członek zarządu. */
export interface RoleRequest {
  id: number;
  user_id: number;
  user_name: string;
  /** Jednoznaczny identyfikator osoby – imię i nazwisko mogą się powtarzać. */
  user_email: string;
  requested_role: Role;
  previous_role: Role;
  justification: string;
  status: RoleRequestStatus;
  requested_by_id: number;
  requested_by_name: string;
  created_at: string;
  decided_by_id: number | null;
  decided_by_name: string | null;
  decided_at: string | null;
  decision_note: string | null;
  governance_exception: boolean;
  /** Ostrzeżenia dla rozpatrującego (np. przekroczona zalecana liczba administratorów). */
  warnings?: string[];
}
