import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Assessment } from "../../api/types";
import { ReviewDate } from "./ReviewDate";
import { RiskTrendChart } from "./RiskTrendChart";

const entry = (id: number, assessedAt: string, score: number, residual: number | null = null) => ({
  id, assessed_at: assessedAt, score, residual_score: residual, likelihood: 1, impact: score, level: "low",
  residual_likelihood: null, residual_impact: null, residual_level: null, rationale: null, next_review_on: null,
  assessed_by_id: 1, assessed_by_name: "Risk Manager",
}) as Assessment;

describe("RiskTrendChart", () => {
  it("opisuje trend od najstarszej do najnowszej oceny", () => {
    // API zwraca historię od najnowszej.
    render(<RiskTrendChart history={[entry(2, "2026-06-01T10:00:00Z", 8, 4), entry(1, "2026-01-01T10:00:00Z", 20)]} />);
    const chart = screen.getByRole("img");
    expect(chart).toHaveAccessibleName(/2 ocen, od 20 .* do 8 .*ostatni wynik szczątkowy 4/);
    expect(screen.queryByText(/po kolejnej ocenie/)).not.toBeInTheDocument();
  });

  it("przy jednej ocenie zapowiada linię trendu, bez historii nic nie rysuje", () => {
    const { rerender } = render(<RiskTrendChart history={[entry(1, "2026-01-01T10:00:00Z", 12)]} />);
    expect(screen.getByText(/linia pojawi się po kolejnej ocenie/)).toBeInTheDocument();
    rerender(<RiskTrendChart history={[]} />);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});

describe("ReviewDate", () => {
  it("oznacza ryzyko do przeglądu tekstem", () => {
    const { rerender } = render(<ReviewDate risk={{ next_review_on: "2026-03-01", review_due: true }} />);
    expect(screen.getByText("do przeglądu")).toBeInTheDocument();
    rerender(<ReviewDate risk={{ next_review_on: "2027-03-01", review_due: false }} />);
    expect(screen.queryByText("do przeglądu")).not.toBeInTheDocument();
    rerender(<ReviewDate risk={{ next_review_on: null, review_due: false }} />);
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});
