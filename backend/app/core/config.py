from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas.user import Email, Password

BUNDLED_MAIL_HOST = "mailpit"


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
    PUBLIC_URL: str = "http://localhost:8080"
    SMTP_HOST: str = BUNDLED_MAIL_HOST
    MAIL_INBOX_URL: str = "/mailpit/"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str = "Chat <noreply@chat.local>"
    SMTP_USE_TLS: bool = False
    SMTP_START_TLS: bool | None = None
    SMTP_TIMEOUT_SECONDS: int = 5
    PASSWORD_RESET_HOURS: int = 1
    RESET_REQUEST_LIMIT: int = 3
    RESET_REQUEST_WINDOW_SECONDS: int = 900
    ANONYMOUS_WRITE_LIMIT: int = 20
    ANONYMOUS_WRITE_WINDOW_SECONDS: int = 900
    PASSWORD_HASH_CONCURRENCY: int = 4
    PASSWORD_HASH_QUEUE_LIMIT: int = 64
    ADMIN_EMAIL: Email = "admin@chat.test"
    ADMIN_PASSWORD: Password = "admin12345"
    XMPP_AUTH_SECRET: str = "chat-xmpp-extauth-secret"
    XMPP_API_URL: str = "http://ejabberd:5281/api"
    XMPP_API_TIMEOUT_SECONDS: float = 5.0
    XMPP_DOMAIN: str = "a.chat.test"
    XMPP_MUC_DOMAIN: str = "conference.a.chat.test"
    XMPP_PEER_DOMAIN: str = "b.chat.test"
    XMPP_API_ENABLED: bool = True
    XMPP_RECONCILE_SECONDS: float = 300.0
    XMPP_RECONCILE_RETRY_SECONDS: float = 10.0
    XMPP_GATEWAY_DOMAIN: str = "gw.a.chat.test"
    XMPP_GATEWAY_SECRET: str = "chat-xmpp-gateway-secret"
    XMPP_GATEWAY_HOST: str = "ejabberd"
    XMPP_GATEWAY_PORT: int = 5347
    XMPP_GATEWAY_RETRY_SECONDS: float = 2.0
    LOADTEST_PASSWORD: str = "loadtest-pass-1"
    LOADTEST_CLIENTS: int = 50
    LOGIN_IP_LIMIT: int = 100
    TYPING_RELAY_INTERVAL_SECONDS: float = 2.0
    PRESENCE_IDLE_SECONDS: int = 60
    PRESENCE_SWEEP_SECONDS: float = 1.0
    PRESENCE_OFFLINE_GRACE_SECONDS: float = 1.0
    PRESENCE_FIRST_ACTIVITY_SECONDS: float = 5.0
    UPLOAD_DIR: Path = Path("/data/uploads")
    MAX_FILE_BYTES: int = 20971520
    MAX_IMAGE_BYTES: int = 3145728
    PENDING_UPLOAD_TTL_HOURS: int = 24

    @property
    def bundled_inbox_url(self) -> str | None:
        return self.MAIL_INBOX_URL if self.SMTP_HOST == BUNDLED_MAIL_HOST else None


settings = Settings()
