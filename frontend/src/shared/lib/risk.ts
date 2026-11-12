import type { RiskLevel } from "../../api/types";

/** Progi poziomów z obowiązującej wersji (`/api/v1/risk-settings`) – górne granice low, medium, high. */
export interface Thresholds {
  low_max: number;
  medium_max: number;
  high_max: number;
}

/**
 * Poziom wyniku według progów z API – do kolorowania macierzy i podglądu w formularzu.
 * Poziomy ryzyk w tabelach podaje backend (pole `level`), tu nie ma żadnej kopii wartości.
 */
export function riskLevel(score: number, t: Thresholds): RiskLevel {
  if (score <= t.low_max) return "low";
  if (score <= t.medium_max) return "medium";
  if (score <= t.high_max) return "high";
  return "critical";
}

export const LEVELS: RiskLevel[] = ["low", "medium", "high", "critical"];

/** Kolory statusowe zarezerwowane dla poziomów ryzyka – zawsze razem z etykietą tekstową. */
export const LEVEL_STYLE: Record<RiskLevel, { badge: string; cell: string; hex: string }> = {
  low: { badge: "bg-emerald-100 text-emerald-800 ring-emerald-600/20", cell: "bg-emerald-200", hex: "#059669" },
  medium: { badge: "bg-amber-100 text-amber-800 ring-amber-600/20", cell: "bg-amber-200", hex: "#d97706" },
  high: { badge: "bg-orange-100 text-orange-800 ring-orange-600/20", cell: "bg-orange-300", hex: "#ea580c" },
  critical: { badge: "bg-red-100 text-red-800 ring-red-600/20", cell: "bg-red-400", hex: "#dc2626" },
};
