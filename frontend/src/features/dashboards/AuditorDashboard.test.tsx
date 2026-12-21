import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { makeMe, mockApi } from "../../test/api";
import AuditorDashboard from "./AuditorDashboard";

vi.mock("../../auth/session", () => ({ useCurrentUser: () => makeMe({ role: "auditor" }) }));

const entries = Array.from({ length: 35 }, (_, i) => ({
  id: 100 - i, occurred_at: "2026-12-20T10:00:00Z", actor_id: 1, actor_email: `osoba${i}@mail.pl`,
  action: "UPDATE", entity_type: "risks", entity_id: i + 1, changes: { score: { old: 4, new: 6 } },
}));

describe("AuditorDashboard – audit log", () => {
  it("pokazuje 10 najnowszych wpisów, „Pokaż więcej” dokłada kolejne, „Zwiń” wraca do 10", async () => {
    mockApi({
      "GET /api/v1/audit-log": { body: entries },
      "GET /api/v1/users": { body: [] },
      "GET /api/v1/role-requests": { body: [] },
      "GET /api/v1/acceptances": { body: [] },
      "GET /api/v1/audit-log/checkpoints": { body: [] },
    });
    const user = userEvent.setup();
    render(<MemoryRouter><AuditorDashboard /></MemoryRouter>);

    expect(await screen.findByText("Pokazano 10 z 35")).toBeInTheDocument();
    expect(screen.getByText("osoba9@mail.pl")).toBeInTheDocument();
    expect(screen.queryByText("osoba10@mail.pl")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Zwiń" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Pokaż więcej" }));
    expect(screen.getByText("Pokazano 30 z 35")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Pokaż więcej" }));
    expect(screen.getByText("Pokazano 35 z 35")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Pokaż więcej" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Zwiń" }));
    expect(screen.getByText("Pokazano 10 z 35")).toBeInTheDocument();
    expect(screen.queryByText("osoba10@mail.pl")).not.toBeInTheDocument();
  });
});
