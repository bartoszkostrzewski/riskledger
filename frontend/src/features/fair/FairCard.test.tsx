import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import type { FairAssessment, Risk } from "../../api/types";
import { mockApi } from "../../test/api";
import { FairCard } from "./FairCard";
import { FairExposureCard } from "./FairExposureCard";

const RISK = { id: 3, can: { run_fair: true } } as unknown as Risk;
const FAIR = {
  id: 1, risk_id: 3, frequency_min: 0.5, frequency_most_likely: 2, frequency_max: 6, loss_min: 10000,
  loss_most_likely: 50000, loss_max: 400000, rationale: "Incydenty w branży", iterations: 10000, seed: 42,
  ale: 245727, p10: 30000, p50: 203074, p90: 529351, p95: 652774, probability_of_loss: 0.863,
  lec: [{ loss: 0, probability: 0.863 }, { loss: 5000, probability: 0.85 }, { loss: 500000, probability: 0.11 }],
  created_by_name: "Rita Manager", created_at: "2026-11-30T10:00:00Z",
} as FairAssessment;

// Kwoty z Intl zawierają twarde spacje – porównujemy po ich ujednoliceniu.
const text = (s: string) => s.replace(/\s/g, " ");

describe("FAIR", () => {
  it("pokazuje wynik, kluczowe punkty krzywej i źródło szacunków", async () => {
    mockApi({ "GET /api/v1/risks/3/fair": { body: [FAIR] } });
    render(<FairCard risk={RISK} />);
    const ale = await screen.findByText((_, el) => el?.tagName === "P" && text(el.textContent ?? "") === "245 727 zł");
    expect(ale).toBeInTheDocument();
    expect(screen.getByText("86,3%")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Kluczowe punkty krzywej przekroczenia strat" })).toHaveTextContent(/10%/);
    expect(screen.getByText(/Źródło: Incydenty w branży/)).toHaveTextContent("ziarno 42");
  });

  it("Risk Manager uruchamia symulację z szacunkami (przecinek dziesiętny też działa)", async () => {
    let posted: Record<string, unknown> | null = null;
    mockApi({
      "GET /api/v1/risks/3/fair": { body: [] },
      "POST /api/v1/risks/3/fair": ({ init }) => { posted = JSON.parse(String(init.body)); return { status: 201, body: FAIR }; },
    });
    render(<FairCard risk={RISK} />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Oszacuj straty" }));
    const inputs = screen.getAllByRole("spinbutton");
    for (const [input, value] of inputs.map((el, i) => [el, ["0.5", "2", "6", "10000", "50000", "400000"][i]] as const)) {
      await user.type(input, value);
    }
    await user.type(screen.getByLabelText("Źródło szacunków"), "Raport branżowy 2026");
    await user.click(screen.getByRole("button", { name: "Uruchom symulację" }));
    expect(posted).toEqual({
      frequency_min: 0.5, frequency_most_likely: 2, frequency_max: 6, loss_min: 10000, loss_most_likely: 50000,
      loss_max: 400000, rationale: "Raport branżowy 2026",
    });
  });

  it("bez uprawnienia: brak przycisku i informacja, kto szacuje", async () => {
    mockApi({ "GET /api/v1/risks/3/fair": { body: [] } });
    render(<FairCard risk={{ ...RISK, can: { run_fair: false } } as Risk} />);
    expect(await screen.findByText(/Straty w PLN szacuje Risk Manager/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Oszacuj straty" })).not.toBeInTheDocument();
  });

  it("ekspozycja w panelu: suma ALE i największe ryzyka z linkami", async () => {
    mockApi({ "GET /api/v1/dashboard/fair": { body: {
      total_ale: 1_250_000, risks_with_fair: 2, open_risks: 5,
      top: [{ risk_id: 3, asset_name: "Baza klientów", threat_name: "Ransomware", ale: 1_000_000, p90: 2_400_000,
              assessed_at: "2026-11-30T10:00:00Z" }],
    } } });
    render(<MemoryRouter><FairExposureCard /></MemoryRouter>);
    expect(await screen.findByRole("link", { name: "Baza klientów" })).toHaveAttribute("href", "/risks/3");
    expect(text(screen.getByText(/1 250 000/).textContent ?? "")).toBe("1 250 000 zł");
    expect(screen.getByText(/dla 2 z 5 otwartych ryzyk/)).toBeInTheDocument();
  });
});
