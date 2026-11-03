# RiskLedger

Aplikacja GRC do ewidencji aktywów informacyjnych i szacowania ryzyka wg **ISO/IEC 27001 / 27005**.

- **Backend:** FastAPI, SQLAlchemy 2, Pydantic v2, PostgreSQL 16, Alembic
- **Frontend:** React, TypeScript, Vite, Tailwind, Recharts
- Całość działa w Docker Compose.

## Uruchomienie (Windows + Docker Desktop)

```powershell
copy .env.example .env      # opcjonalnie, domyślne wartości działają bez tego
docker compose up -d --build
```

Migracje bazy uruchamiają się automatycznie przy starcie kontenera `backend`.

- Swagger UI: http://localhost:8000/docs
- Healthcheck: http://localhost:8000/health
- Frontend: http://localhost:5173

## Pierwsze logowanie

Po starcie baza nie ma żadnych kont. Utwórz pierwszego administratora (hasło min. 12 znaków, wpisywane niewidocznie):

```powershell
docker compose exec backend python -m app.cli create-admin --email admin@firma.pl --name "Imię Nazwisko"
```

W Swaggerze kliknij **Authorize** i podaj e-mail (pole `username`) oraz hasło. Kolejne konta zakłada admin
przez `POST /api/v1/users`. Konta się nie usuwa, tylko dezaktywuje (`PATCH` z `"is_active": false`).
Token jest ważny 8 godzin (`ACCESS_TOKEN_EXPIRE_MINUTES`); poza developmentem ustaw własny `JWT_SECRET` w `.env`.

## Praca na co dzień

```powershell
docker compose logs -f backend                # logi
docker compose exec backend pytest            # testy
docker compose exec backend alembic revision --autogenerate -m "opis"   # migracja po zmianie modeli
docker compose exec backend alembic upgrade head
docker compose exec backend alembic downgrade -1
docker compose exec backend alembic check     # czy modele i migracje są zgodne
```

Kod z `backend/` jest montowany w kontenerze (hot reload). `--build` jest potrzebny tylko po zmianie
`requirements*.txt` lub `Dockerfile`.

## Struktura

```
backend/
  app/
    config.py      ustawienia (zmienne środowiskowe)
    database.py    engine, sesja, Base, get_db
    models.py      modele SQLAlchemy
    schemas.py     schematy Pydantic
    routers/       endpointy /api/v1/<zasób>
    services/      czysta logika domenowa (punktacja ryzyka, progi)
  alembic/         migracje
  tests/           pytest (SQLite w pamięci)
frontend/          React + TS (panele ról, logowanie), zob. frontend/README.md
```

## Model oceny

- Aktywo: poufność, integralność, dostępność w skali **1–3**. Krytyczność = max(C, I, A).
- Ryzyko: prawdopodobieństwo × skutek, oba w skali **1–5**. Wynik 1–25.
- Poziomy: low ≤ 4, medium ≤ 9, high ≤ 16, critical > 16.
