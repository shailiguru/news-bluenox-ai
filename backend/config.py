from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_path: str = str(BASE_DIR / "data" / "news.db")
    port: int = 8001
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    max_summary_tokens: int = 400
    scrape_delay_seconds: float = 2.0
    resend_api_key: str = ""
    alert_email: str = ""
    auth_password_hash: str = ""


# Load .env manually to handle empty shell env vars overriding .env values
def _load_settings() -> Settings:
    """Load settings, preferring .env file values over empty env vars."""
    import os
    from dotenv import dotenv_values

    env_path = BASE_DIR / ".env"
    if env_path.exists():
        env_values = dotenv_values(str(env_path))
        # Only override env vars that are empty/unset with .env values
        for key, value in env_values.items():
            if value and not os.environ.get(key):
                os.environ[key] = value

    return Settings()


settings = _load_settings()
