import type { RiskLevel } from "../../api/types";

// Kopia progów z backend/app/services/risk.py – wyłącznie do kolorowania macierzy w UI.
// Źródłem prawdy jest backend (pole `level` w odpowiedzi API).
export function riskLevel(score: number): RiskLevel {
  if (score <= 4) return "low";
  if (score <= 9) return "medium";
  if (score <= 16) return "high";
  return "critical";
}

// ZAŁOŻENIE tymczasowe: apetyt na ryzyko = górna granica poziomu „medium”.
// Docelowo konfigurowalny i zwracany przez API.
export const RISK_APPETITE = 9;
export const isAboveAppetite = (score: number) => score > RISK_APPETITE;

export const LEVELS: RiskLevel[] = ["low", "medium", "high", "critical"];

/** Kolory statusowe zarezerwowane dla poziomów ryzyka – zawsze razem z etykietą tekstową. */
export const LEVEL_STYLE: Record<RiskLevel, { badge: string; cell: string; hex: string }> = {
  low: { badge: "bg-emerald-100 text-emerald-800 ring-emerald-600/20", cell: "bg-emerald-200", hex: "#059669" },
  medium: { badge: "bg-amber-100 text-amber-800 ring-amber-600/20", cell: "bg-amber-200", hex: "#d97706" },
  high: { badge: "bg-orange-100 text-orange-800 ring-orange-600/20", cell: "bg-orange-300", hex: "#ea580c" },
  critical: { badge: "bg-red-100 text-red-800 ring-red-600/20", cell: "bg-red-400", hex: "#dc2626" },
};

export function isOverdue(due: string | null, status: string, today = new Date()): boolean {
  if (!due || status === "done") return false;
  return new Date(due) < new Date(today.toDateString());
}
