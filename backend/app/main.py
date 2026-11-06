from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.database import engine
from app.routers import assets, audit_log, auth, threats, users

# Schemat bazy tworzą wyłącznie migracje Alembic (uruchamiane w entrypoincie kontenera).
app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(assets.router)
app.include_router(threats.router)
app.include_router(audit_log.router)


@app.get("/health", tags=["system"])
def health():
    """Healthcheck – sprawdza też połączenie z PostgreSQL."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "up"}
