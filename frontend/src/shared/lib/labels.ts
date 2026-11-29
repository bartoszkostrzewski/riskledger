import type {
  AcceptanceStatus, AssetType, Classification, CloseReason, FindingClassification, FindingStatus, PlanStatus, RiskLevel,
  Implementation, RiskStatus, Role, RoleRequestStatus, SoaStatus, ThreatSource, TreatmentStrategy,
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
  assigned: "Przypisane",
  in_progress: "W realizacji",
  submitted: "Zgłoszone do weryfikacji",
  verified: "Zweryfikowane",
  rejected: "Odrzucone – do poprawy",
  cancelled: "Anulowane",
};

export const PLAN_STATUS_STYLE: Record<PlanStatus, string> = {
  assigned: "bg-slate-100 text-slate-700 ring-slate-500/20",
  in_progress: "bg-sky-50 text-sky-800 ring-sky-600/20",
  submitted: "bg-violet-50 text-violet-800 ring-violet-600/20",
  verified: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
  rejected: "bg-amber-50 text-amber-800 ring-amber-600/20",
  cancelled: "bg-slate-100 text-slate-500 ring-slate-500/20 line-through",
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

/** Powód zamknięcia ryzyka. */
export const CLOSE_REASON_LABEL: Record<CloseReason, string> = {
  no_longer_exists: "Przestało istnieć",
  reduced: "Zredukowane",
  accepted: "Zaakceptowane",
};

export const ACCEPTANCE_STATUS_LABEL: Record<AcceptanceStatus, string> = {
  pending: "Czeka na decyzję zarządu",
  rejected: "Odrzucona",
  valid: "Ważna",
  review_required: "Do przeglądu",
  expired: "Wygasła",
  revoked: "Cofnięta",
  superseded: "Zastąpiona",
};

export const ACCEPTANCE_STATUS_STYLE: Record<AcceptanceStatus, string> = {
  pending: "bg-violet-50 text-violet-800 ring-violet-600/20",
  rejected: "bg-slate-100 text-slate-600 ring-slate-500/20",
  valid: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
  review_required: "bg-amber-50 text-amber-800 ring-amber-600/20",
  expired: "bg-red-50 text-red-800 ring-red-600/20",
  revoked: "bg-slate-100 text-slate-600 ring-slate-500/20",
  superseded: "bg-slate-100 text-slate-500 ring-slate-500/20",
};

export const FINDING_CLASSIFICATION_LABEL: Record<FindingClassification, string> = {
  major_nonconformity: "Niezgodność krytyczna",
  minor_nonconformity: "Niezgodność drobna",
  observation: "Obserwacja",
  opportunity: "Możliwość doskonalenia",
  good_practice: "Dobra praktyka",
};

export const FINDING_CLASSIFICATION_STYLE: Record<FindingClassification, string> = {
  major_nonconformity: "bg-red-100 text-red-800 ring-red-600/20",
  minor_nonconformity: "bg-orange-100 text-orange-800 ring-orange-600/20",
  observation: "bg-sky-50 text-sky-800 ring-sky-600/20",
  opportunity: "bg-violet-50 text-violet-800 ring-violet-600/20",
  good_practice: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
};

export const FINDING_STATUS_LABEL: Record<FindingStatus, string> = {
  open: "Otwarte",
  action_planned: "Działanie zaplanowane",
  action_done: "Działanie wykonane – do weryfikacji",
  closed: "Zamknięte",
};

export const SOA_STATUS_LABEL: Record<SoaStatus, string> = {
  draft: "Wersja robocza",
  pending: "Czeka na zatwierdzenie",
  approved: "Zatwierdzona",
  rejected: "Odrzucona",
};

export const SOA_STATUS_STYLE: Record<SoaStatus, string> = {
  draft: "bg-sky-50 text-sky-800 ring-sky-600/20",
  pending: "bg-violet-50 text-violet-800 ring-violet-600/20",
  approved: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
  rejected: "bg-slate-100 text-slate-600 ring-slate-500/20",
};

/** Stan wdrożenia kontroli, która ma zastosowanie. */
export const IMPLEMENTATION_LABEL: Record<Implementation, string> = {
  implemented: "Wdrożona",
  partially_implemented: "Wdrożona częściowo",
  planned: "Planowana",
  not_implemented: "Niewdrożona",
};

/** Grupy kontroli Annex A (temat normy → nazwa z numerem). */
export const ANNEX_A_THEME_LABEL: Record<string, string> = {
  Organizational: "A.5 Organizacyjne",
  People: "A.6 Ludzie",
  Physical: "A.7 Fizyczne",
  Technological: "A.8 Technologiczne",
};
