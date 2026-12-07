from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "喜+喜小程序 API"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "xijiaxi-dev-secret-key-please-change-in-production-2026"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    DATABASE_URL: str = "sqlite:///./data/xijiaxi.db"
    REDIS_URL: str = ""

    MOCK_EXTERNAL_SERVICES: bool = True
    WECHAT_APPID: str = ""
    WECHAT_APPSECRET: str = ""
    WECHAT_MCH_ID: str = ""
    WECHAT_API_V3_KEY: str = ""
    WECHAT_NOTIFY_URL: str = "http://127.0.0.1:8000/api/v1/store/wechat-notify"

    COMMISSION_FREEZE_DAYS: int = 7
    PROMO_H5_BASE_URL: str = "http://localhost:5174"
    UPLOAD_DIR: str = "./data/uploads"
    PRIVATE_UPLOAD_DIR: str = "./data/private_uploads"
    PUBLIC_BASE_URL: str = "http://127.0.0.1:8000"

    DEFAULT_ADMIN_PHONE: str = "13800000000"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@123456"

    CORS_ORIGINS: list[str] = ["*"]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def ensure_dirs(self) -> None:
        Path(self.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.PRIVATE_UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
        if self.DATABASE_URL.startswith("sqlite:///"):
            db_path = Path(self.DATABASE_URL.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
