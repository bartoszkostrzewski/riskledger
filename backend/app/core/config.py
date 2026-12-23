from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Sekret wpisany w kod (i w docker-compose.yml) – zna go każdy, kto widział repozytorium.
DEV_JWT_SECRET = "dev-only-insecure-jwt-secret-change-me"  # noqa: S105 – jawnie deweloperski, odrzucany w production
# Klucz K łańcucha audit logu (HMAC, audit/chain.py) – jawny tylko do pracy lokalnej, odrzucany w production.
DEV_AUDIT_HMAC_KEY = "dev-only-insecure-audit-hmac-key-change-me"  # jawnie deweloperski, produkcja go odrzuca


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # development: domyślne, jawne sekrety są dozwolone; production: aplikacja nie wystartuje z nimi.
    app_env: Literal["development", "production"] = "development"

    database_url: str = "postgresql+psycopg://grc:grc_secret@localhost:5433/grc"
    cors_origins: list[str] = ["http://localhost:5173"]
    app_name: str = "GRC – Rejestr aktywów i ryzyk (ISO 27001)"

    # JWT (lokalne logowanie do czasu wdrożenia Keycloak). Domyślny sekret wyłącznie dla developmentu.
    jwt_secret: str = Field(default=DEV_JWT_SECRET, min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=480, ge=1)  # 8 h, jeden dzień pracy

    # Klucz HMAC wpisów audit logu (wersja 2). Trzymany wyłącznie poza bazą (zmienna środowiskowa): kto ma tylko
    # dostęp do bazy, nie przeliczy łańcucha po zmianie wpisu. Utrata klucza = wpisów v2 nie da się sprawdzić.
    audit_hmac_key: str = Field(default=DEV_AUDIT_HMAC_KEY, min_length=32, repr=False)

    # Codzienny punkt kontrolny łańcucha ze znacznikiem czasu RFC 3161 (zadanie app.jobs.audit_checkpoint).
    # Do TSA trafia wyłącznie skrót. TSA_CERT_FILE: certyfikat(y) PEM urzędu do weryfikacji podpisu tokenu.
    audit_checkpoint_enabled: bool = True
    audit_checkpoint_interval_hours: int = Field(default=24, ge=1)
    audit_checkpoint_dir: str = "/var/lib/riskledger/checkpoints"   # kopia poza bazą (osobny wolumen)
    tsa_url: str = "https://freetsa.org/tsr"
    tsa_cert_file: str | None = None

    # Ochrona przed zgadywaniem haseł: tyle nieudanych prób blokuje konto na tyle minut.
    login_max_failed_attempts: int = Field(default=10, ge=1)
    login_lockout_minutes: int = Field(default=15, ge=1)

    # Raporty PDF: daty i godziny w strefie organizacji (w bazie i API wszystko jest w UTC).
    report_timezone: str = "Europe/Warsaw"

    # Logowanie: "local" – hasła w aplikacji (testy, tryb awaryjny), "oidc" – Keycloak (docker-compose).
    auth_mode: Literal["local", "oidc"] = "local"
    # Wystawca jak w tokenie (adres widziany z przeglądarki) i adres kluczy osiągalny z backendu.
    oidc_issuer: str = "http://localhost:8080/realms/riskledger"
    oidc_jwks_url: str = "http://localhost:8080/realms/riskledger/protocol/openid-connect/certs"
    oidc_audience: str = "riskledger-api"
    oidc_client_id: str = "riskledger-frontend"   # klient publiczny frontendu (PKCE), podawany w /auth/config
    # Konto administracyjne Keycloaka do zakładania kont (CLI keycloak-provision); w compose tylko development.
    keycloak_admin_url: str = "http://localhost:8080"
    keycloak_admin_user: str = "admin"
    keycloak_admin_password: str | None = None

    # Podatności pakietów z OSV.dev: adres API, włącznik (np. bez internetu) i odstęp zadania w tle.
    osv_enabled: bool = True
    osv_url: str = "https://api.osv.dev"
    osv_sync_interval_hours: int = Field(default=24, ge=1)

    @model_validator(mode="after")
    def _refuse_dev_secret_in_production(self) -> "Settings":
        # Z jawnym sekretem każdy mógłby podpisać sobie token dowolnego użytkownika, także admina.
        if self.app_env == "production" and self.jwt_secret == DEV_JWT_SECRET:
            raise ValueError(
                "APP_ENV=production wymaga własnego JWT_SECRET. Wygeneruj go: "
                "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        # Z jawnym kluczem każdy z dostępem do bazy przeliczyłby łańcuch po zmianie wpisu.
        if self.app_env == "production" and self.audit_hmac_key == DEV_AUDIT_HMAC_KEY:
            raise ValueError(
                "APP_ENV=production wymaga własnego AUDIT_HMAC_KEY (co najmniej 32 znaki, przechowywany poza bazą). "
                "Wygeneruj go: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        return self

    @property
    def audit_key(self) -> bytes:
        return self.audit_hmac_key.encode("utf-8")


settings = Settings()
