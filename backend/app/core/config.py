from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REDIS_URL: str = "redis://localhost:6379"
    CACHE_TTL_SECONDS: int = Field(default=60, gt=0)
    DEBUG: bool = False
    USER_AGENT: str = "MyRSSAggregator/1.0"
    SMTP_HOST: str | None = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = "kseniazuzleva2395@gmail.com"
    SMTP_PASSWORD: str | None = None
    EMAIL_FROM: str | None = "kseniazuzleva2395@gmail.com"
    APP_BASE_URL: str = "http://localhost:3000"
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "logs"
    LOG_FILE: str = "backend.log"
    LOG_MAX_BYTES: int = 10485760
    LOG_BACKUP_COUNT: int = 5

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
