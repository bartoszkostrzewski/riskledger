import type {
  AssetType, Classification, PlanStatus, RiskLevel, RiskStatus, Role, RoleRequestStatus, ThreatSource, TreatmentStrategy,
} from "../../api/types";

export const ROLE_LABEL: Record<Role, string> = {
  admin: "Administrator",
  risk_manager: "Risk Manager",
  employee: "Pracownik",
  board: "Zarząd",
  auditor: "Audytor",
};

export const LEVEL_LABEL: Record<RiskLevel, string> = {
  low: "Niskie",
  medium: "Średnie",
  high: "Wysokie",
  critical: "Krytyczne",
};

export const ASSET_TYPE_LABEL: Record<AssetType, string> = {
  information: "Informacja",
  software: "Oprogramowanie",
  hardware: "Sprzęt",
  service: "Usługa",
  people: "Ludzie",
  facility: "Obiekt",
};

export const CLASSIFICATION_LABEL: Record<Classification, string> = {
  public: "Publiczne",
  internal: "Wewnętrzne",
  confidential: "Poufne",
  secret: "Tajne",
};

export const RISK_STATUS_LABEL: Record<RiskStatus, string> = {
  identified: "Zidentyfikowane",
  assessed: "Oszacowane",
  treating: "W postępowaniu",
  accepted: "Zaakceptowane",
  closed: "Zamknięte",
};

export const TREATMENT_LABEL: Record<TreatmentStrategy, string> = {
  mitigate: "Redukcja",
  accept: "Akceptacja",
  transfer: "Transfer",
  avoid: "Unikanie",
};

export const ROLE_REQUEST_STATUS_LABEL: Record<RoleRequestStatus, string> = {
  pending: "Oczekuje",
  approved: "Zatwierdzony",
  rejected: "Odrzucony",
};

export const PLAN_STATUS_LABEL: Record<PlanStatus, string> = {
  planned: "Zaplanowany",
  in_progress: "W realizacji",
  done: "Zakończony",
  overdue: "Po terminie",
};

export const formatDate = (iso: string | null) =>
  iso ? new Date(iso).toLocaleDateString("pl-PL") : "—";

export const formatDateTime = (iso: string) =>
  new Date(iso).toLocaleString("pl-PL", { dateStyle: "short", timeStyle: "short" });

/** Skala CIA aktywa (1–3). */
export const CIA_LABEL: Record<number, string> = {
  1: "niska",
  2: "średnia",
  3: "wysoka",
};

/** Źródło zagrożenia (ISO 27005): działanie celowe, przypadkowe, techniczne, środowiskowe. */
export const THREAT_SOURCE_LABEL: Record<ThreatSource, string> = {
  human_deliberate: "Człowiek – celowe",
  human_accidental: "Człowiek – przypadkowe",
  technical: "Techniczne",
  environmental: "Środowiskowe",
};

/** Podpis osoby na listach wyboru. E-mail (unikalny klucz) przychodzi z API tylko do osób, które wyznaczają właścicieli. */
export const personLabel = (p: { full_name: string; email?: string | null }) =>
  p.email ? `${p.full_name} (${p.email})` : p.full_name;
