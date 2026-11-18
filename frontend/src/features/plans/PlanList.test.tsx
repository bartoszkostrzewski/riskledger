import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import type { MitigationPlan } from "../../api/types";
import { mockApi } from "../../test/api";
import { PlanList } from "./PlanList";

const PLAN = {
  id: 3, risk_id: 1, asset_name: "Serwer plików", threat_name: "Ransomware", title: "Kopie zapasowe offline",
  description: null, annex_a_control: "A.8.13", annex_a_title: "Information backup", status: "in_progress",
  responsible_id: 2, responsible_name: "Jan Wykonawca", due_date: "2026-12-01", overdue: false, completed_at: null,
  created_by_name: "Rita Manager", created_at: "2026-11-01T10:00:00Z", verification_exception: null,
  cancelled_at: null, cancelled_by_name: null, cancel_reason: null, my_relation: [], can: {},
} as unknown as MitigationPlan;

describe("PlanList", () => {
  it("szczegóły zadania rozwija się z klawiatury, a przycisk mówi, czy są otwarte", async () => {
    mockApi({ "GET /api/v1/plans/3/submissions": { body: [] } });
    render(<MemoryRouter><PlanList plans={[PLAN]} onChanged={vi.fn()} /></MemoryRouter>);
    const toggle = screen.getByRole("button", { name: /Kopie zapasowe offline/ });
    expect(toggle).toHaveAttribute("aria-expanded", "false");

    const user = userEvent.setup();
    await user.tab();
    expect(toggle).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(await screen.findByText("Brak zgłoszeń wykonania.")).toBeInTheDocument();
  });
});
