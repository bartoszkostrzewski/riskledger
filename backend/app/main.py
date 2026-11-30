from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core import errors, listing
from app.core.config import settings
from app.core.database import engine
from app.core.logging import configure_logging, request_logging
from app import models  # noqa: F401  (rejestruje wszystkie modele przed pierwszym zapytaniem)
from app.assets import router as assets
from app.audit import router as audit_log
from app.identity import router as identity
from app.reports import router as reports
from app.soa import router as soa
from app.risks import router as risks
from app.threats import router as threats

configure_logging()

# Schemat bazy tworzą wyłącznie migracje Alembic (uruchamiane w entrypoincie kontenera).
# Dokumentacja API (Swagger) tylko poza produkcją: na produkcji nie zdradzamy powierzchni ataku,
# a strona Swaggera ładuje skrypty z CDN, czego nie dopuszcza polityka CSP (frontend/Caddyfile).
DOCS = settings.app_env != "production"

app = FastAPI(
    title=settings.app_name, version="0.1.0",
    docs_url="/docs" if DOCS else None, redoc_url="/redoc" if DOCS else None,
    openapi_url="/openapi.json" if DOCS else None,
    # Przycisk Authorize w Swaggerze przy logowaniu przez Keycloak: klient publiczny frontendu z PKCE.
    swagger_ui_init_oauth={"clientId": settings.oidc_client_id, "usePkceWithAuthorizationCodeGrant": True,
                           "scopes": "openid"} if settings.auth_mode == "oidc" else None,
)

app.middleware("http")(request_logging)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[listing.TOTAL_HEADER],   # liczba wyników dla stronicowania w przeglądarce
)

errors.install(app)

app.include_router(identity.auth_router)
app.include_router(identity.users_router)
app.include_router(identity.role_requests_router)
app.include_router(identity.delegations_router)
app.include_router(assets.router)
app.include_router(threats.router)
app.include_router(risks.router)
app.include_router(risks.plans_router)
app.include_router(risks.settings_router)
app.include_router(risks.acceptances_router)
app.include_router(risks.dashboard_router)
app.include_router(audit_log.router)
app.include_router(audit_log.findings_router)
app.include_router(reports.router)
app.include_router(soa.router)


@app.get("/health", tags=["system"])
def health():
    """Healthcheck – sprawdza też połączenie z PostgreSQL."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "up"}
