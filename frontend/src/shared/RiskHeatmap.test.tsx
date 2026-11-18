import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { describe, expect, it } from "vitest";

import type { RiskMatrix } from "../api/types";
import { mockApi } from "../test/api";
import { RiskHeatmap } from "./RiskHeatmap";

const level = (score: number) => (score <= 4 ? "low" : score <= 9 ? "medium" : score <= 16 ? "high" : "critical");

/** Macierz jak z API: wiersze od P = 5 do 1, w wierszu S od 1 do 5; `counts` to liczba ryzyk w komórkach "P,S". */
function matrix(counts: Record<string, number>, mode: "inherent" | "residual" = "inherent"): RiskMatrix {
  const cells = [5, 4, 3, 2, 1].flatMap((l) => [1, 2, 3, 4, 5].map((i) => ({
    likelihood: l, impact: i, score: l * i, level: level(l * i), above_appetite: l * i > 9, count: counts[`${l},${i}`] ?? 0,
  })));
  return { mode, settings_version: 1, appetite: 9, cells, not_assessed: 2 } as RiskMatrix;
}

function Location() {
  const { pathname, search } = useLocation();
  return <p data-testid="location">{pathname + search}</p>;
}

function renderHeatmap(mode: "inherent" | "residual" = "inherent") {
  return render(
    <MemoryRouter initialEntries={["/board"]}>
      <Routes>
        <Route path="/board" element={<RiskHeatmap mode={mode} />} />
        <Route path="/risks" element={<Location />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("RiskHeatmap", () => {
  it("rysuje 25 komórek z opisem dostępnym dla czytnika ekranu", async () => {
    mockApi({ "GET /api/v1/risks/matrix": { body: matrix({ "4,5": 3, "1,1": 1 }) } });
    renderHeatmap();
    const cell = await screen.findByRole("button", { name: "P=4, S=5, wynik 20 (Krytyczne), ponad apetytem: 3 ryzyk" });
    expect(cell).toHaveTextContent("3");
    expect(cell).toBeEnabled();
    expect(screen.getAllByRole("button")).toHaveLength(25);
    expect(screen.getByRole("group", { name: "Macierz ryzyka nieodłącznego 5×5" })).toBeInTheDocument();
  });

  it("pusta komórka jest nieaktywna", async () => {
    mockApi({ "GET /api/v1/risks/matrix": { body: matrix({}) } });
    renderHeatmap();
    expect(await screen.findByRole("button", { name: /^P=3, S=3,/ })).toBeDisabled();
  });

  it("kliknięcie otwiera rejestr zawężony do komórki i trybu", async () => {
    mockApi({ "GET /api/v1/risks/matrix": { body: matrix({ "2,3": 4 }, "residual") } });
    renderHeatmap("residual");
    await userEvent.click(await screen.findByRole("button", { name: /^P=2, S=3,/ }));
    expect(screen.getByTestId("location")).toHaveTextContent("/risks?likelihood=2&impact=3&mode=residual");
  });

  it("pokazuje ryzyka bez oceny i apetyt w legendzie", async () => {
    mockApi({ "GET /api/v1/risks/matrix": { body: matrix({}) } });
    renderHeatmap();
    expect(await screen.findByText("Bez oceny nieodłączne: 2 (poza macierzą)")).toBeInTheDocument();
    expect(screen.getByText(/ponad apetytem \(> 9\)/)).toBeInTheDocument();
  });

  it("błąd API zamiast macierzy", async () => {
    mockApi({ "GET /api/v1/risks/matrix": { status: 403, body: { detail: "Brak uprawnień" } } });
    renderHeatmap();
    expect(await screen.findByText(/Nie udało się pobrać macierzy: Brak uprawnień/)).toBeInTheDocument();
  });
});
