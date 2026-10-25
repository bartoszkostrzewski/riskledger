from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import models  # noqa: F401  (rejestruje modele w Base.metadata)
from app.config import settings
from app.database import Base, engine
from app.routers import assets


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Na start: tworzymy tabele. Docelowo zastąpi to Alembic (migracje).
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(assets.router)


@app.get("/health", tags=["system"])
def health():
    """Healthcheck – sprawdza też połączenie z PostgreSQL."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "up"}
