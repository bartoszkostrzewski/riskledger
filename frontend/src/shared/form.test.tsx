import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { ThreatForm } from "../features/threats/ThreatForm";
import { mockApi } from "../test/api";
import { useConfirm } from "./form";

const THREAT = { id: 7, code: "TH-21", name: "Awaria zasilania", description: null, source: "environmental", archived_at: null };

describe("formularz (na przykładzie zagrożenia)", () => {
  it("błąd z API pokazuje się przy polu i jest z nim powiązany dla czytnika ekranu", async () => {
    mockApi({ "POST /api/v1/threats": { status: 409, body: { detail: "Zagrożenie o tym kodzie już istnieje", field: "code" } } });
    render(<ThreatForm threat={null} onSaved={vi.fn()} onCancel={vi.fn()} />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Kod (opcjonalnie)"), "TH-21");
    await user.type(screen.getByLabelText("Nazwa"), "Awaria zasilania");
    await user.click(screen.getByRole("button", { name: "Dodaj zagrożenie" }));

    const code = screen.getByLabelText("Kod (opcjonalnie)");
    await waitFor(() => expect(code).toHaveAttribute("aria-invalid", "true"));
    expect(code).toHaveAccessibleDescription("Zagrożenie o tym kodzie już istnieje");
    // Nad formularzem tylko ogólna wskazówka – ta sama treść nie powtarza się dwa razy.
    expect(screen.getByRole("alert")).toHaveTextContent("Popraw zaznaczone pola.");
    expect(screen.getByLabelText("Nazwa")).not.toHaveAttribute("aria-invalid");

    // Poprawienie pola zdejmuje z niego błąd przed ponownym wysłaniem.
    await user.type(code, "X");
    expect(code).not.toHaveAttribute("aria-invalid");
  });

  it("podwójne wysłanie (Enter i klik naraz) tworzy jedno żądanie", async () => {
    let release: () => void = () => {};
    const fetchMock = mockApi({ "POST /api/v1/threats": { status: 201, body: THREAT } });
    const respond = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation((input, init) => new Promise((resolve) => {
      release = () => resolve(respond(input, init));
    }));
    const onSaved = vi.fn();
    render(<ThreatForm threat={null} onSaved={onSaved} onCancel={vi.fn()} />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Nazwa"), "Awaria zasilania");

    const form = screen.getByRole("button", { name: "Dodaj zagrożenie" }).closest("form")!;
    form.requestSubmit();
    form.requestSubmit();
    expect(await screen.findByRole("button", { name: "Zapisywanie…" })).toBeDisabled();
    release();
    await waitFor(() => expect(onSaved).toHaveBeenCalledOnce());
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("polskie komunikaty walidacji z 422", async () => {
    mockApi({
      "POST /api/v1/threats": {
        status: 422,
        body: { detail: [{ loc: ["body", "name"], msg: "String should have at most 200 characters", type: "string_too_long", ctx: { max_length: 200 } }] },
      },
    });
    render(<ThreatForm threat={null} onSaved={vi.fn()} onCancel={vi.fn()} />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Nazwa"), "Pożar");
    await user.click(screen.getByRole("button", { name: "Dodaj zagrożenie" }));
    expect(await screen.findByText("Najwyżej 200 znaków")).toBeInTheDocument();
  });
});

function ConfirmHarness() {
  const { confirm, dialog } = useConfirm();
  const [answer, setAnswer] = useState("brak");
  return (
    <>
      {dialog}
      <button type="button" onClick={async () => setAnswer(String(await confirm({
        title: "Zarchiwizować „CRM”?", message: "Aktywo zniknie z ewidencji.", confirmLabel: "Archiwizuj", danger: true,
      })))}>
        Archiwizuj CRM
      </button>
      <p data-testid="answer">{answer}</p>
    </>
  );
}

describe("potwierdzenie", () => {
  it("pyta w oknie dialogowym z fokusem na „Anuluj”", async () => {
    render(<ConfirmHarness />);
    await userEvent.click(screen.getByRole("button", { name: "Archiwizuj CRM" }));
    const dialog = screen.getByRole("dialog", { name: "Zarchiwizować „CRM”?" });
    expect(dialog).toHaveTextContent("Aktywo zniknie z ewidencji.");
    expect(screen.getByRole("button", { name: "Anuluj" })).toHaveFocus();
  });

  it("zwraca true po potwierdzeniu i false po anulowaniu", async () => {
    render(<ConfirmHarness />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Archiwizuj CRM" }));
    await user.click(screen.getByRole("button", { name: "Archiwizuj" }));
    expect(screen.getByTestId("answer")).toHaveTextContent("true");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Archiwizuj CRM" }));
    await user.click(screen.getByRole("button", { name: "Anuluj" }));
    expect(screen.getByTestId("answer")).toHaveTextContent("false");
  });

  it("po zamknięciu fokus wraca na przycisk, który otworzył okno", async () => {
    render(<ConfirmHarness />);
    const user = userEvent.setup();
    const opener = screen.getByRole("button", { name: "Archiwizuj CRM" });
    await user.click(opener);
    await user.keyboard("{Enter}");   // Enter na „Anuluj” (fokus startowy)
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });
});
