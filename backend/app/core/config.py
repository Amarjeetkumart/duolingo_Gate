from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Postgres in production; can be overridden with a SQLite URL for local
    # quick-start/testing (e.g. "sqlite:///./dev.db").
    database_url: str = "postgresql+psycopg2://gate_user:gate_pass@localhost:5432/gate_app"

    jwt_secret_key: str = "CHANGE_ME_IN_PRODUCTION"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    gemini_api_key: str = ""

    cors_origins: list[str] = [
        "http://localhost:5173",   # web dev (if PWA build is used)
        "http://localhost:19006",  # Expo web preview
        "exp://localhost:19000",   # Expo dev client
    ]


settings = Settings()
