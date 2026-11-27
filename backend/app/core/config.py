from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=True, env_ignore_empty=True)

    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Online Chat Server"
    DATABASE_URL: str = "postgresql+psycopg://chat:chat@db:5432/chat"


settings = Settings()
