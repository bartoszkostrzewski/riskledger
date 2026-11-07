Frontend RiskLedger: React + Vite + TypeScript + Tailwind v4 + Recharts.

Uruchomienie: `docker compose up -d --build` w katalogu głównym, potem http://localhost:5173
(lokalnie bez Dockera: `npm install` i `npm run dev` w katalogu `frontend`).

Struktura:
  src/api/         klient HTTP (dokleja token), typy API, hooki danych (konta z API, reszta mocki)
  src/auth/        sesja JWT (token tylko w pamięci) i mapowanie rola → panel
  src/components/  komponenty współdzielone (Layout, karty, tabele, macierz ryzyka)
  src/lib/         etykiety PL, progi poziomów do kolorowania, helpery
  src/mocks/       dane przykładowe, do usunięcia po powstaniu endpointów
  src/pages/       panele ról: /admin, /risk-manager, /employee, /board, /auditor

Do podmiany później:
  - implementacje w `api/hooks.ts` → wywołania API zamiast mocków
  - `api/types.ts` → typy generowane z OpenAPI (openapi-typescript)
