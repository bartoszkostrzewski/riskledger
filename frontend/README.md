Frontend RiskLedger: React + Vite + TypeScript + Tailwind v4 + Recharts.

Uruchomienie: `docker compose up -d --build` w katalogu głównym, potem http://localhost:5173
(lokalnie bez Dockera: `npm install` i `npm run dev` w katalogu `frontend`).

Struktura:
  src/app/         trasy, strażnicy tras (tylko UX – uprawnienia sprawdza API), Layout
  src/api/         klient HTTP (dokleja token), hooki danych, typy
                   schema.d.ts – typy wygenerowane z OpenAPI, types.ts – aliasy na nie
  src/auth/        sesja JWT (token tylko w pamięci) i mapowanie rola → panel
  src/features/    ekrany według obszaru: account (logowanie, zmiana hasła), users, role-requests, audit,
                   assets (/assets), threats (/threats), risks (/risks, /risks/:id), plans (/plans),
                   dashboards (panele ról: /admin, /risk-manager, /employee, /board, /auditor)
  src/shared/      komponenty i helpery współdzielone: ui, macierz ryzyka, lib/ (etykiety PL, progi, lookup)

Typy API:
  npm run gen:api                       backend na http://localhost:8000
  docker compose exec -e API_SCHEMA_URL=http://backend:8000/openapi.json frontend npm run gen:api
Po każdej zmianie API uruchom generator i zacommituj schema.d.ts.

Uprawnienia w UI: przyciski aktywuje pole `can` z odpowiedzi API (ten sam silnik co autoryzacja),
a nie warunki na roli w kodzie frontendu. Niedostępna akcja jest widoczna, ale wyłączona, z podpowiedzią.
Operacje bez konkretnego obiektu (menu, „Dodaj aktywo”) sterują `abilities` z `/api/v1/auth/me`.
