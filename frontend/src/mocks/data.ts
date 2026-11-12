// Dane przykładowe dla paneli – używane, dopóki nie powstaną endpointy.
// Nie importuj tego modułu bezpośrednio w stronach; korzystaj z hooków w src/api/hooks.ts.
import type { Asset, DirectoryEntry, MitigationPlan, Threat } from "../api/types";

const daysFromNow = (n: number) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
};
const hoursAgo = (n: number) => new Date(Date.now() - n * 3_600_000).toISOString();

// Katalog osób ma ten sam kształt co GET /api/v1/users/directory (bez e-maili).
export const users: DirectoryEntry[] = [
  { id: 1, full_name: "Anna Nowak", role: "admin", is_active: true, eligible_for: [] },
  { id: 2, full_name: "Piotr Wiśniewski", role: "risk_manager", is_active: true, eligible_for: ["asset_owner", "assignee"] },
  { id: 3, full_name: "Marek Zieliński", role: "employee", is_active: true, eligible_for: ["asset_owner", "risk_owner", "assignee"] },
  { id: 4, full_name: "Ewa Kamińska", role: "employee", is_active: true, eligible_for: ["asset_owner", "risk_owner", "assignee"] },
  { id: 5, full_name: "Jan Kowalski", role: "board", is_active: true, eligible_for: ["asset_owner", "risk_owner"] },
  { id: 6, full_name: "Tomasz Lewandowski", role: "employee", is_active: false, eligible_for: ["asset_owner", "risk_owner", "assignee"] },
];

export const threats: Threat[] = [
  { id: 1, code: "T-01", name: "Ransomware", source: "human_deliberate", archived_at: null },
  { id: 2, code: "T-02", name: "Phishing / przejęcie konta", source: "human_deliberate", archived_at: null },
  { id: 3, code: "T-03", name: "Awaria sprzętu", source: "technical", archived_at: null },
  { id: 4, code: "T-04", name: "Błąd konfiguracji", source: "human_accidental", archived_at: null },
  { id: 5, code: "T-05", name: "Pożar / zalanie", source: "environmental", archived_at: null },
  { id: 6, code: "T-06", name: "Wyciek danych przez pracownika", source: "human_deliberate", archived_at: null },
];

// Jak w backendzie (risks/scoring.py): krytyczność 1→1, 2→3, 3→5.
const SUGGESTED_IMPACT: Record<number, number> = { 1: 1, 2: 3, 3: 5 };

const asset = (
  id: number, name: string, asset_type: Asset["asset_type"], classification: Asset["classification"],
  c: number, i: number, a: number, owner_id: number | null, location: string | null = null,
): Asset => ({
  id, name, description: null, asset_type, classification, location,
  confidentiality: c, integrity: i, availability: a, owner_id,
  criticality: Math.max(c, i, a), suggested_impact: SUGGESTED_IMPACT[Math.max(c, i, a)],
  created_at: hoursAgo(24 * (30 - id)), archived_at: null,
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

// Przykładowe plany wskazują na przykładowe ryzyka; wystarczy im para (aktywo, zagrożenie) do podpisu.
export interface SampleRisk {
  id: number;
  asset_id: number;
  threat_id: number;
}

export const risks: SampleRisk[] = [
  [1, 1, 1], [2, 2, 6], [3, 2, 2], [4, 3, 4], [5, 4, 2], [6, 5, 5], [7, 6, 1], [8, 7, 4], [9, 8, 5], [10, 3, 3],
  [11, 4, 3],
].map(([id, asset_id, threat_id]) => ({ id, asset_id, threat_id }));

export const plans: MitigationPlan[] = [
  { id: 1, risk_id: 1, title: "Kopie zapasowe offline (3-2-1)", annex_a_control: "A.8.13", status: "in_progress", responsible_id: 3, due_date: daysFromNow(14), completed_at: null },
  { id: 2, risk_id: 1, title: "EDR na serwerach", annex_a_control: "A.8.7", status: "planned", responsible_id: 3, due_date: daysFromNow(-5), completed_at: null },
  { id: 3, risk_id: 2, title: "DLP dla poczty", annex_a_control: "A.8.12", status: "in_progress", responsible_id: 3, due_date: daysFromNow(30), completed_at: null },
  { id: 4, risk_id: 4, title: "Przegląd konfiguracji GPO", annex_a_control: "A.8.9", status: "done", responsible_id: 3, due_date: daysFromNow(-20), completed_at: daysFromNow(-22) },
  { id: 5, risk_id: 6, title: "Ubezpieczenie mienia", annex_a_control: "A.5.30", status: "done", responsible_id: 4, due_date: daysFromNow(-60), completed_at: daysFromNow(-61) },
  { id: 6, risk_id: 2, title: "Szkolenie z ochrony danych", annex_a_control: "A.6.3", status: "planned", responsible_id: 4, due_date: daysFromNow(-2), completed_at: null },
];
