"""Application configuration loaded from environment variables."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Core
    app_name: str = "Finance Copilot"
    environment: str = "development"
    secret_key: str = "change-me-in-production"
    frontend_origin: str = "http://localhost:5173"

    # Auth
    session_days: int = 30
    code_ttl_minutes: int = 15

    # Database
    database_url: str = "postgresql+psycopg2://finance:finance@db:5432/finance_copilot"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-5.6"
    openai_code_model: str = "gpt-5.6-codex"
    openai_realtime_model: str = "gpt-5.6-realtime"
    openai_voice: str = "alloy"

    # SMTP (compatible with any Nodemailer-style SMTP provider)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Finance Copilot <no-reply@financecopilot.app>"
    smtp_starttls: bool = True

    # Storage
    upload_dir: str = "/data/uploads"
    artifact_dir: str = "/data/artifacts"
    max_upload_mb: int = 40


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
