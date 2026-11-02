# RiskLedger

Aplikacja GRC do ewidencji aktywów informacyjnych i szacowania ryzyka wg **ISO/IEC 27001 / 27005**.

- **Backend:** FastAPI, SQLAlchemy 2, Pydantic v2, PostgreSQL 16, Alembic
- **Frontend:** React, TypeScript, Tailwind, Recharts (w przygotowaniu)
- Całość działa w Docker Compose.

## Uruchomienie (Windows + Docker Desktop)

```powershell
copy .env.example .env      # opcjonalnie, domyślne wartości działają bez tego
docker compose up -d --build
```

Migracje bazy uruchamiają się automatycznie przy starcie kontenera `backend`.

- Swagger UI: http://localhost:8000/docs
- Healthcheck: http://localhost:8000/health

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
frontend/          (w przygotowaniu)
```

## Model oceny

- Aktywo: poufność, integralność, dostępność w skali **1–3**. Krytyczność = max(C, I, A).
- Ryzyko: prawdopodobieństwo × skutek, oba w skali **1–5**. Wynik 1–25.
- Poziomy: low ≤ 4, medium ≤ 9, high ≤ 16, critical > 16.
