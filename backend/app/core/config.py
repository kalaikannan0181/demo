from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_ENV: str = "development"
    DEBUG: bool = True
    APP_NAME: str = "VAEL Saree Atelier API"
    API_V1_PREFIX: str = "/api/v1"
    DATABASE_URL: str = "sqlite:///./vael_dev.db"
    FRONTEND_URL: str = "http://localhost:8443"
    BACKEND_URL: str = "http://127.0.0.1:8000"
    CORS_ORIGINS: str = ""
    SECRET_KEY: str = Field(default="", repr=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30
    COOKIE_SECURE: bool | None = None
    AUTO_SEED_CATALOG: bool = True
    TAX_RATE: float = 0.05
    FREE_SHIPPING_THRESHOLD: int = 10000
    STANDARD_SHIPPING_FEE: int = 250
    MEDIA_UPLOAD_DIR: str = "uploads"

    # Payment (Razorpay)
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = Field(default="", repr=False)
    RAZORPAY_WEBHOOK_SECRET: str = Field(default="", repr=False)

    # Media (Cloudinary)
    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = Field(default="", repr=False)

    # Email (Resend)
    RESEND_API_KEY: str = Field(default="", repr=False)
    EMAIL_FROM: str = "VAEL <orders@example.com>"

    # Logistics (Shiprocket)
    SHIPROCKET_EMAIL: str = ""
    SHIPROCKET_PASSWORD: str = Field(default="", repr=False)
    SHIPROCKET_BASE_URL: str = "https://apiv2.shiprocket.in/v1/external"

    # Location (Google Maps)
    GOOGLE_MAPS_API_KEY: str = Field(default="", repr=False)

    # Cache (Redis)
    REDIS_URL: str = ""

    @property
    def secure_cookies(self) -> bool:
        return self.COOKIE_SECURE if self.COOKIE_SECURE is not None else self.APP_ENV == "production"

    @property
    def allowed_origins(self) -> list[str]:
        origins = [self.FRONTEND_URL, "http://127.0.0.1:8443", "http://localhost:8443"]
        if self.CORS_ORIGINS:
            origins.extend(o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip())
        return list(dict.fromkeys(origins))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
