import { describe, expect, it, vi } from "vitest";

import { mockApi } from "../test/api";
import { ApiError, apiGet, apiGetPage, apiPost, FIELDS_INVALID, setAccessToken, setUnauthorizedHandler } from "./client";

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (err) {
    return err as ApiError;
  }
  throw new Error("Oczekiwano błędu API");
}

describe("klient API", () => {
  it("dołącza token jako nagłówek Bearer", async () => {
    const fetchMock = mockApi({ "GET /api/v1/assets": { body: [] } });
    setAccessToken("abc");
    await apiGet("/api/v1/assets");
    const headers = fetchMock.mock.calls[0][1]?.headers as Record<string, string>;
    expect(headers.Authorization).toBe("Bearer abc");
  });

  it("przypisuje błędy walidacji 422 do pól i tłumaczy komunikaty", async () => {
    mockApi({
      "POST /api/v1/assets": {
        status: 422,
        body: { detail: [
          { loc: ["body", "name"], msg: "String should have at least 2 characters", type: "string_too_short", ctx: { min_length: 2 } },
          { loc: ["body", "assessment", "impact"], msg: "Input should be less than or equal to 5", type: "less_than_equal", ctx: { le: 5 } },
          { loc: ["body", "owner_id"], msg: "Field required", type: "missing" },
        ] },
      },
    });
    const err = await failure(apiPost("/api/v1/assets", {}));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(err.message).toBe(FIELDS_INVALID);
    expect(err.fields).toEqual({
      name: "Wpisz co najmniej 2 znaki",
      "assessment.impact": "Wartość nie może być większa niż 5",
      owner_id: "Pole jest wymagane",
    });
  });

  it("błąd całego obiektu (walidator modelu) zostaje komunikatem ogólnym", async () => {
    mockApi({
      "POST /api/v1/delegations": {
        status: 422,
        body: { detail: [{ loc: ["body"], msg: "Value error, Koniec zastępstwa nie może być przed początkiem", type: "value_error" }] },
      },
    });
    const err = await failure(apiPost("/api/v1/delegations", {}));
    expect(err.message).toBe("Koniec zastępstwa nie może być przed początkiem");
    expect(err.fields).toEqual({});
  });

  it("błąd domenowy z polem trafia także do tego pola", async () => {
    mockApi({ "POST /api/v1/threats": { status: 409, body: { detail: "Zagrożenie o tym kodzie już istnieje", field: "code" } } });
    const err = await failure(apiPost("/api/v1/threats", {}));
    expect(err.status).toBe(409);
    expect(err.message).toBe("Zagrożenie o tym kodzie już istnieje");
    expect(err.fields).toEqual({ code: "Zagrożenie o tym kodzie już istnieje" });
  });

  it("czyta liczbę wyników z nagłówka X-Total-Count", async () => {
    mockApi({ "GET /api/v1/risks": { body: [{ id: 1 }, { id: 2 }], headers: { "X-Total-Count": "57" } } });
    await expect(apiGetPage("/api/v1/risks?limit=2")).resolves.toEqual({ items: [{ id: 1 }, { id: 2 }], total: 57 });
  });

  it("bez nagłówka liczba wyników to długość strony", async () => {
    mockApi({ "GET /api/v1/findings": { body: [{ id: 1 }] } });
    await expect(apiGetPage("/api/v1/findings")).resolves.toMatchObject({ total: 1 });
  });

  it("401 przy zalogowanej sesji wywołuje wylogowanie", async () => {
    mockApi({ "GET /api/v1/auth/me": { status: 401, body: { detail: "Token wygasł" } } });
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);
    setAccessToken("expired");
    await failure(apiGet("/api/v1/auth/me"));
    expect(onUnauthorized).toHaveBeenCalledOnce();
    setUnauthorizedHandler(null);
  });
});

describe("pobieranie plików", () => {
  it("bierze nazwę pliku z Content-Disposition", async () => {
    const { filenameFrom } = await import("./client");
    expect(filenameFrom('attachment; filename="rejestr-ryzyk-29-11-2026.pdf"', "x.pdf")).toBe("rejestr-ryzyk-29-11-2026.pdf");
    expect(filenameFrom(null, "x.pdf")).toBe("x.pdf");
  });

  it("zapisuje PDF z tokenem w nagłówku (zwykły link nie zadziała)", async () => {
    const { apiDownload } = await import("./client");
    const fetchMock = mockApi({
      "GET /api/v1/reports/risk-register.pdf": {
        body: "%PDF", headers: { "Content-Disposition": 'attachment; filename="rejestr-ryzyk.pdf"' },
      },
    });
    // jsdom nie ma URL.createObjectURL – dokładamy na czas testu i zdejmujemy w finally.
    const createObjectURL = vi.fn(() => "blob:raport");
    Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    setAccessToken("abc");
    try {
      await expect(apiDownload("/api/v1/reports/risk-register.pdf", "raport.pdf")).resolves.toBe("rejestr-ryzyk.pdf");
      expect((fetchMock.mock.calls[0][1]?.headers as Record<string, string>).Authorization).toBe("Bearer abc");
      expect(createObjectURL).toHaveBeenCalledOnce();
      expect(click).toHaveBeenCalledOnce();
    } finally {
      delete (URL as { createObjectURL?: unknown }).createObjectURL;
      delete (URL as { revokeObjectURL?: unknown }).revokeObjectURL;
    }
  });
});
