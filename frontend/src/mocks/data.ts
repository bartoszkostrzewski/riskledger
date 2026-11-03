// Dane przykładowe dla paneli – używane, dopóki nie powstaną endpointy.
// Nie importuj tego modułu bezpośrednio w stronach; korzystaj z hooków w src/api/hooks.ts.
import type { Asset, AuditEntry, MitigationPlan, Risk, Threat, User } from "../api/types";
import { riskLevel } from "../lib/risk";

const daysFromNow = (n: number) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
};
const hoursAgo = (n: number) => new Date(Date.now() - n * 3_600_000).toISOString();

export const users: User[] = [
  { id: 1, email: "admin@firma.pl", full_name: "Anna Nowak", role: "admin", is_active: true },
  { id: 2, email: "rm@firma.pl", full_name: "Piotr Wiśniewski", role: "risk_manager", is_active: true },
  { id: 3, email: "it@firma.pl", full_name: "Marek Zieliński", role: "asset_owner", is_active: true },
  { id: 4, email: "hr@firma.pl", full_name: "Ewa Kamińska", role: "asset_owner", is_active: true },
  { id: 5, email: "prezes@firma.pl", full_name: "Jan Kowalski", role: "board", is_active: true },
  { id: 6, email: "stazysta@firma.pl", full_name: "Tomasz Lewandowski", role: "asset_owner", is_active: false },
];

export const threats: Threat[] = [
  { id: 1, code: "T-01", name: "Ransomware", source: "human_deliberate" },
  { id: 2, code: "T-02", name: "Phishing / przejęcie konta", source: "human_deliberate" },
  { id: 3, code: "T-03", name: "Awaria sprzętu", source: "technical" },
  { id: 4, code: "T-04", name: "Błąd konfiguracji", source: "human_accidental" },
  { id: 5, code: "T-05", name: "Pożar / zalanie", source: "environmental" },
  { id: 6, code: "T-06", name: "Wyciek danych przez pracownika", source: "human_deliberate" },
];

const asset = (
  id: number, name: string, asset_type: Asset["asset_type"], classification: Asset["classification"],
  c: number, i: number, a: number, owner_id: number | null, location: string | null = null,
): Asset => ({
  id, name, description: null, asset_type, classification, location,
  confidentiality: c, integrity: i, availability: a, owner_id,
  criticality: Math.max(c, i, a), created_at: hoursAgo(24 * (30 - id)),
});

export const assets: Asset[] = [
  asset(1, "System ERP", "software", "confidential", 3, 3, 3, 3, "Serwerownia A"),
  asset(2, "Baza danych klientów", "information", "secret", 3, 3, 2, 3, "Serwerownia A"),
  asset(3, "Kontroler domeny AD", "hardware", "internal", 2, 3, 3, 3, "Serwerownia A"),
  asset(4, "Laptopy pracowników", "hardware", "internal", 2, 1, 2, 3),
  asset(5, "Akta osobowe", "information", "confidential", 3, 2, 1, 4, "Archiwum HR"),
  asset(6, "System kadrowo-płacowy", "service", "confidential", 3, 3, 2, 4),
  asset(7, "Strona WWW", "service", "public", 1, 2, 2, null),
  asset(8, "Biuro główne", "facility", "internal", 1, 1, 3, null, "Warszawa"),
];

const risk = (
  id: number, asset_id: number, threat_id: number, likelihood: number, impact: number,
  status: Risk["status"], treatment: Risk["treatment"], residual: [number, number] | null = null,
): Risk => ({
  id, asset_id, threat_id, vulnerability: null, likelihood, impact,
  residual_likelihood: residual?.[0] ?? null, residual_impact: residual?.[1] ?? null,
  treatment, status, risk_owner_id: 2,
  score: likelihood * impact,
  residual_score: residual ? residual[0] * residual[1] : null,
  level: riskLevel(likelihood * impact),
});

export const risks: Risk[] = [
  risk(1, 1, 1, 4, 5, "treating", "mitigate", [2, 5]),
  risk(2, 2, 6, 3, 5, "treating", "mitigate", [2, 4]),
  risk(3, 2, 2, 4, 4, "assessed", null),
  risk(4, 3, 4, 3, 4, "treating", "mitigate", [2, 3]),
  risk(5, 4, 2, 4, 2, "accepted", "accept", [4, 2]),
  risk(6, 5, 5, 2, 3, "assessed", "transfer", [2, 1]),
  risk(7, 6, 1, 3, 5, "identified", null),
  risk(8, 7, 4, 3, 2, "identified", null),
  risk(9, 8, 5, 1, 4, "closed", "transfer", [1, 2]),
  risk(10, 3, 3, 2, 5, "identified", null),
  risk(11, 4, 3, 3, 1, "accepted", "accept", [3, 1]),
];

export const plans: MitigationPlan[] = [
  { id: 1, risk_id: 1, title: "Kopie zapasowe offline (3-2-1)", annex_a_control: "A.8.13", status: "in_progress", responsible_id: 3, due_date: daysFromNow(14), completed_at: null },
  { id: 2, risk_id: 1, title: "EDR na serwerach", annex_a_control: "A.8.7", status: "planned", responsible_id: 3, due_date: daysFromNow(-5), completed_at: null },
  { id: 3, risk_id: 2, title: "DLP dla poczty", annex_a_control: "A.8.12", status: "in_progress", responsible_id: 3, due_date: daysFromNow(30), completed_at: null },
  { id: 4, risk_id: 4, title: "Przegląd konfiguracji GPO", annex_a_control: "A.8.9", status: "done", responsible_id: 3, due_date: daysFromNow(-20), completed_at: daysFromNow(-22) },
  { id: 5, risk_id: 6, title: "Ubezpieczenie mienia", annex_a_control: "A.5.30", status: "done", responsible_id: 4, due_date: daysFromNow(-60), completed_at: daysFromNow(-61) },
  { id: 6, risk_id: 2, title: "Szkolenie z ochrony danych", annex_a_control: "A.6.3", status: "planned", responsible_id: 4, due_date: daysFromNow(-2), completed_at: null },
];

export const auditLog: AuditEntry[] = [
  { id: 6, at: hoursAgo(1), user_id: 2, action: "update", entity: "risk", entity_id: 1, summary: "Zmiana ryzyka szczątkowego na 2×5" },
  { id: 5, at: hoursAgo(3), user_id: 3, action: "create", entity: "asset", entity_id: 8, summary: "Dodano aktywo „Biuro główne”" },
  { id: 4, at: hoursAgo(5), user_id: 5, action: "login", entity: "user", entity_id: 5, summary: "Logowanie" },
  { id: 3, at: hoursAgo(26), user_id: 1, action: "update", entity: "user", entity_id: 6, summary: "Dezaktywacja konta" },
  { id: 2, at: hoursAgo(30), user_id: 2, action: "create", entity: "mitigation_plan", entity_id: 6, summary: "Nowy plan „Szkolenie z ochrony danych”" },
  { id: 1, at: hoursAgo(50), user_id: 4, action: "update", entity: "asset", entity_id: 5, summary: "Zmiana klasyfikacji na „Poufne”" },
];
