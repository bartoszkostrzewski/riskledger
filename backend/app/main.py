from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core import errors
from app.core.config import settings
from app.core.database import engine
from app import models  # noqa: F401  (rejestruje wszystkie modele przed pierwszym zapytaniem)
from app.assets import router as assets
from app.audit import router as audit_log
from app.identity import router_auth as auth, router_role_requests as role_requests, router_users as users
from app.threats import router as threats

# Schemat bazy tworzą wyłącznie migracje Alembic (uruchamiane w entrypoincie kontenera).
app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

errors.install(app)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(role_requests.router)
app.include_router(assets.router)
app.include_router(threats.router)
app.include_router(audit_log.router)


@app.get("/health", tags=["system"])
def health():
    """Healthcheck – sprawdza też połączenie z PostgreSQL."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "up"}
