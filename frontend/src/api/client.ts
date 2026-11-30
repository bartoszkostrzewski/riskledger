const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// Token trzymamy wyłącznie w pamięci (nie w localStorage): skrypt wstrzyknięty przez XSS
// nie wyciągnie go z magazynu przeglądarki. Koszt: odświeżenie strony = ponowne logowanie.
let accessToken: string | null = null;
let onUnauthorized: (() => void) | null = null;
let onPasswordChangeRequired: (() => void) | null = null;

/** Kod błędu z API, gdy hasło nadane przez administratora trzeba najpierw zmienić. */
export const PASSWORD_CHANGE_REQUIRED = "password_change_required";

export const setAccessToken = (token: string | null) => {
  accessToken = token;
};

/** Wywoływane, gdy API odrzuci token (wygasł, konto zablokowane) – sesja wylogowuje użytkownika. */
export const setUnauthorizedHandler = (handler: (() => void) | null) => {
  onUnauthorized = handler;
};

/** Wywoływane, gdy API zażąda zmiany hasła (np. admin zresetował je w trakcie sesji). */
export const setPasswordChangeHandler = (handler: (() => void) | null) => {
  onPasswordChangeRequired = handler;
};

/** Komunikat ogólny, gdy wszystkie błędy walidacji dotyczą konkretnych pól. */
export const FIELDS_INVALID = "Popraw zaznaczone pola";

export class ApiError extends Error {
  /** Błędy przypisane do pól formularza: nazwa pola w API (np. "owner_id", "assessment.impact") → komunikat. */
  public fields: Record<string, string>;

  constructor(public status: number, message: string, public code?: string, fields: Record<string, string> = {}) {
    super(message);
    this.fields = fields;
  }
}

interface ValidationIssue {
  loc?: (string | number)[];
  msg?: string;
  type?: string;
  ctx?: Record<string, unknown>;
}

/** Komunikaty Pydantic po polsku; własne walidatory backendu mają już polskie treści („Value error, …”). */
function issueMessage({ type, msg = "", ctx = {} }: ValidationIssue): string {
  switch (type) {
    case "missing": return "Pole jest wymagane";
    case "string_too_short": return `Wpisz co najmniej ${ctx.min_length} znaki`;
    case "string_too_long": return `Najwyżej ${ctx.max_length} znaków`;
    case "greater_than_equal": return `Wartość nie może być mniejsza niż ${ctx.ge}`;
    case "less_than_equal": return `Wartość nie może być większa niż ${ctx.le}`;
    case "greater_than": return `Wartość musi być większa niż ${ctx.gt}`;
    case "int_parsing": case "int_type": return "Wpisz liczbę całkowitą";
    case "date_parsing": case "date_from_datetime_parsing": case "date_type": return "Nieprawidłowa data";
    case "enum": case "literal_error": return "Niedozwolona wartość";
    case "string_pattern_mismatch": return "Nieprawidłowy format";
    default: return msg.replace(/^Value error, /, "");
  }
}

/** Ścieżka pola bez części „body” ("body.assessment.impact" → "assessment.impact"); błąd całego obiektu → "". */
const fieldOf = (loc: ValidationIssue["loc"] = []) => (loc[0] === "body" ? loc.slice(1) : []).join(".");

function parseError(body: unknown, fallback: string): { message: string; fields: Record<string, string> } {
  const { detail, field } = (body ?? {}) as { detail?: unknown; field?: unknown };
  // Błąd domenowy: tekst, opcjonalnie z polem, którego dotyczy.
  if (typeof detail === "string") return { message: detail, fields: typeof field === "string" ? { [field]: detail } : {} };
  // Błędy walidacji FastAPI (422): lista { loc, msg, type, ctx }.
  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    const general: string[] = [];
    for (const issue of detail as ValidationIssue[]) {
      const name = fieldOf(issue.loc);
      const text = issueMessage(issue);
      if (name) fields[name] ??= text;
      else general.push(text);
    }
    return { message: general.join("; ") || FIELDS_INVALID, fields };
  }
  return { message: fallback, fields: {} };
}

interface RequestOptions {
  json?: unknown;
  form?: Record<string, string>;
  signal?: AbortSignal;
}

async function send(method: string, path: string, { json, form, signal }: RequestOptions = {}): Promise<Response> {
  const headers: Record<string, string> = {};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

  let body: BodyInit | undefined;
  if (form) {
    body = new URLSearchParams(form);
  } else if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  }

  const res = await fetch(`${API_URL}${path}`, { method, headers, body, signal });
  if (res.status === 401 && accessToken) onUnauthorized?.();
  if (!res.ok) {
    const data: unknown = await res.json().catch(() => null);
    const code = (data as { code?: unknown } | null)?.code;
    if (res.status === 403 && code === PASSWORD_CHANGE_REQUIRED) onPasswordChangeRequired?.();
    const { message, fields } = parseError(data, `${res.status} ${res.statusText}`);
    throw new ApiError(res.status, message, typeof code === "string" ? code : undefined, fields);
  }
  return res;
}

async function request<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
  const res = await send(method, path, options);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

/** Strona listy: rekordy i liczba wszystkich pasujących (nagłówek `X-Total-Count`). */
export interface Paged<T> {
  items: T[];
  total: number;
}

export async function apiGetPage<T>(path: string, signal?: AbortSignal): Promise<Paged<T>> {
  const res = await send("GET", path, { signal });
  const items = (await res.json()) as T[];
  const total = Number(res.headers.get("X-Total-Count"));
  return { items, total: Number.isFinite(total) && res.headers.has("X-Total-Count") ? total : items.length };
}

/** Nazwa pliku z nagłówka Content-Disposition (`attachment; filename="…"`). */
export function filenameFrom(disposition: string | null, fallback: string): string {
  const match = disposition?.match(/filename="([^"]+)"/);
  return match ? match[1] : fallback;
}

/**
 * Pobranie pliku (np. raportu PDF). Token jest tylko w pamięci, więc zwykły link `<a href>` nie zadziała:
 * pobieramy przez fetch z nagłówkiem Authorization i zapisujemy blob pod nazwą podaną przez API.
 */
export async function apiDownload(path: string, fallbackName: string): Promise<string> {
  const res = await send("GET", path);
  const filename = filenameFrom(res.headers.get("Content-Disposition"), fallbackName);
  const url = URL.createObjectURL(await res.blob());
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    // Opóźnione zwolnienie: niektóre przeglądarki zaczynają zapis dopiero po zakończeniu kliknięcia.
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return filename;
}

export const apiGet = <T,>(path: string, signal?: AbortSignal) => request<T>("GET", path, { signal });
export const apiPost = <T,>(path: string, json: unknown) => request<T>("POST", path, { json });
export const apiPatch = <T,>(path: string, json: unknown) => request<T>("PATCH", path, { json });
export const apiDelete = (path: string) => request<void>("DELETE", path);
export const apiPostForm = <T,>(path: string, form: Record<string, string>) => request<T>("POST", path, { form });
