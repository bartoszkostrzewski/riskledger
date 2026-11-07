from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://grc:grc_secret@localhost:5433/grc"
    cors_origins: list[str] = ["http://localhost:5173"]
    app_name: str = "GRC – Rejestr aktywów i ryzyk (ISO 27001)"

    # JWT (lokalne logowanie do czasu wdrożenia Keycloak). Domyślny sekret wyłącznie dla developmentu.
    jwt_secret: str = Field(default="dev-only-insecure-jwt-secret-change-me", min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=480, ge=1)  # 8 h, jeden dzień pracy


settings = Settings()
