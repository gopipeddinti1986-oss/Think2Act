from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional
from pydantic import model_validator

class Settings(BaseSettings):
    VERCEL_ENV: str = ""
    APP_ORIGIN: str = "http://localhost:5173"
    CONNECTION_KEY: str = ""
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_PUBLIC_KEY: str = ""
    VAPID_SUBJECT: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    STATIC_DIR: str = ""
    PROJECT_NAME: str = "Think2Act"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    
    # Defaults to local SQLite if PostgreSQL is not running or specified
    DATABASE_URL: str = "sqlite+aiosqlite:///./think2act.db"
    
    # JWT & Security
    JWT_SECRET: str = "think2act_dev_secret_key_2026_local_only"
    SECRET_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    @model_validator(mode="after")
    def sync_secrets(self) -> "Settings":
        self.DATABASE_URL = self.DATABASE_URL.strip()
        for prefix in ("postgres://", "postgresql://"):
            if self.DATABASE_URL.startswith(prefix):
                self.DATABASE_URL = "postgresql+asyncpg://" + self.DATABASE_URL[len(prefix):]
        if self.VERCEL_ENV == "production":
            if not self.SMTP_HOST and self.SMTP_USER and self.SMTP_PASSWORD and self.SMTP_FROM:
                self.SMTP_HOST = "smtp-relay.brevo.com"
            self.ENVIRONMENT = "production"
        if self.SECRET_KEY and self.JWT_SECRET == "think2act_dev_secret_key_2026_local_only":
            self.JWT_SECRET = self.SECRET_KEY
        if self.ENVIRONMENT == "production" and self.JWT_SECRET == "think2act_dev_secret_key_2026_local_only":
            raise ValueError("JWT_SECRET must be explicitly set to a secure key when ENVIRONMENT is 'production'.")
        if self.ENVIRONMENT == "production":
            from urllib.parse import urlsplit
            origin = urlsplit(self.APP_ORIGIN)
            if origin.scheme != "https" or not origin.hostname or origin.path or origin.query or origin.fragment or origin.username:
                raise ValueError("Set APP_ORIGIN to the public HTTPS origin without a trailing slash")
            if len(self.JWT_SECRET) < 32 or not self.DATABASE_URL.startswith("postgresql+asyncpg://"):
                raise ValueError("Production requires PostgreSQL and a strong JWT secret of at least 32 characters")
            if (self.VERCEL_ENV != "production" or self.SMTP_HOST) and not all([self.SMTP_HOST, self.SMTP_FROM, self.SMTP_USER, self.SMTP_PASSWORD]):
                raise ValueError("Production requires SMTP delivery")
            self.BACKEND_CORS_ORIGINS = [self.APP_ORIGIN]
        return self

    # Redis Cache & Queue
    REDIS_URL: Optional[str] = "redis://localhost:6379/0"

    # AI Provider Abstraction
    AI_PROVIDER: str = "mock"  # Options: mock, groq, openai, gemini
    AI_API_KEY: Optional[str] = None
    AI_MODEL: Optional[str] = None
    AI_USD_PER_MILLION_TOKENS: float = 0
    AI_DAILY_LIMIT: int = 50

    # Storage for Uploaded Resumes and Documents
    STORAGE_ENDPOINT: Optional[str] = None
    STORAGE_BUCKET: str = "think2act-documents"
    STORAGE_ACCESS_KEY: Optional[str] = None
    STORAGE_SECRET_KEY: Optional[str] = None

    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://localhost:8000"
    ]

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=(".env", "../.env"),
        extra="allow"
    )

settings = Settings()

