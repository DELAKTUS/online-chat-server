from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=True, env_ignore_empty=True)

    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Online Chat Server"
    DATABASE_URL: str = "postgresql+psycopg://chat:chat@db:5432/chat"
    SESSION_COOKIE_NAME: str = "session"
    SESSION_REMEMBER_DAYS: int = 30
    SESSION_SHORT_HOURS: int = 24
    COOKIE_SECURE: bool = False
    LOGIN_FAILURE_LIMIT: int = 5
    LOGIN_FAILURE_WINDOW_SECONDS: int = 300


settings = Settings()
