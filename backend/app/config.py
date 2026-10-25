from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://grc:grc_secret@localhost:5432/grc"
    cors_origins: list[str] = ["http://localhost:5173"]
    app_name: str = "GRC – Rejestr aktywów i ryzyk (ISO 27001)"


settings = Settings()
