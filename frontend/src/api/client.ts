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

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) {
    super(message);
  }
}

function errorMessage(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  // Błędy walidacji FastAPI (422) to lista obiektów { loc, msg }.
  if (Array.isArray(detail)) return detail.map((d) => (d as { msg?: string })?.msg ?? String(d)).join("; ");
  return fallback;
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
    throw new ApiError(res.status, errorMessage(data, `${res.status} ${res.statusText}`), typeof code === "string" ? code : undefined);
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

export const apiGet = <T,>(path: string, signal?: AbortSignal) => request<T>("GET", path, { signal });
export const apiPost = <T,>(path: string, json: unknown) => request<T>("POST", path, { json });
export const apiPatch = <T,>(path: string, json: unknown) => request<T>("PATCH", path, { json });
export const apiPostForm = <T,>(path: string, form: Record<string, string>) => request<T>("POST", path, { form });
