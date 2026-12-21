import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import type { Finding, Risk } from "../../api/types";
import { mockApi } from "../../test/api";
import EmployeeDashboard from "./EmployeeDashboard";

function finding(overrides: Partial<Finding> = {}): Finding {
  return {
    id: 7, title: "Brak przeglądu uprawnień", description: "Uprawnienia nie były przeglądane od roku.",
    classification: "minor_nonconformity", requires_action: true, status: "action_planned",
    asset_id: null, asset_name: null, risk_id: null, risk_label: null, annex_a_control: null, annex_a_title: null,
    reported_by_id: 5, reported_by_name: "Anna Audytor", reported_at: "2026-12-01T10:00:00Z",
    corrective_action: "Przejrzeć uprawnienia w systemie kadrowym", action_owner_id: 1, action_owner_name: "Ewa Pracownik",
    action_due_date: "2026-12-10", overdue: true, action_planned_by_name: "Rita Manager",
    response: null, response_by_name: null, response_on_behalf_of_name: null, response_at: null,
    review_note: null, closed_by_name: null, closed_at: null, close_note: null, conflict_of_interest: null,
    my_relation: ["action_owner"], can: { report: true },
    ...overrides,
  } as Finding;
}

describe("EmployeeDashboard", () => {
  it("pokazuje działania korygujące z ustaleń, za które pracownik odpowiada", async () => {
    mockApi({
      "GET /api/v1/assets": { body: [] },
      "GET /api/v1/risks": { body: [] },
      "GET /api/v1/plans": { body: [] },
      "GET /api/v1/findings": {
        body: [
          finding({ review_note: "Brak dowodu przeglądu" }),
          finding({ id: 8, title: "Czeka na audytora", status: "action_done", overdue: false, can: {} }),
          finding({ id: 9, title: "Cudze ustalenie", my_relation: [] }),
          finding({ id: 10, title: "Już zamknięte", status: "closed", can: {} }),
        ],
      },
    });
    render(<MemoryRouter><EmployeeDashboard /></MemoryRouter>);

    const link = await screen.findByRole("link", { name: "Brak przeglądu uprawnień" });
    expect(link).toHaveAttribute("href", "/findings?open=7");
    const row = link.closest("tr")!;
    expect(within(row).getByText("zgłoś wykonanie")).toBeInTheDocument();
    expect(within(row).getByText("po terminie")).toBeInTheDocument();
    expect(within(row).getByText(/Audytor odrzucił wykonanie: „Brak dowodu przeglądu”/)).toBeInTheDocument();

    expect(screen.getByText("czeka na audytora")).toBeInTheDocument();
    expect(screen.queryByText("Cudze ustalenie")).not.toBeInTheDocument();
    expect(screen.queryByText("Już zamknięte")).not.toBeInTheDocument();

    // Licznik: tylko ustalenia, w których trzeba jeszcze zgłosić wykonanie.
    const stat = screen.getByText("Ustalenia audytowe").parentElement!;
    expect(within(stat).getByText("1")).toBeInTheDocument();
  });

  it("strategia „Akceptacja” bez wniosku: znaczek i pozycja w „Do decyzji”", async () => {
    const risk = (overrides: Partial<Risk>) => ({
      id: 6, asset_name: "Baza klientów", threat_name: "Ransomware", score: 15, level: "high", status: "assessed",
      treatment: "accept", acceptance_status: null, my_relation: ["risk_owner"], can: { request_acceptance: true },
      ...overrides,
    }) as unknown as Risk;
    mockApi({
      "GET /api/v1/assets": { body: [] },
      "GET /api/v1/plans": { body: [] },
      "GET /api/v1/findings": { body: [] },
      "GET /api/v1/risks": {
        body: [
          risk({}),
          // Wniosek już czeka na zarząd – API nie pozwala złożyć drugiego.
          risk({ id: 7, threat_name: "Pożar", acceptance_status: "pending", can: {} }),
        ],
      },
    });
    render(<MemoryRouter><EmployeeDashboard /></MemoryRouter>);

    expect(await screen.findByText("złóż wniosek o akceptację")).toBeInTheDocument();
    expect(screen.getAllByText("złóż wniosek o akceptację")).toHaveLength(1);
    const stat = screen.getByText("Do decyzji").parentElement!;
    expect(within(stat).getByText("1")).toBeInTheDocument();
  });
});
