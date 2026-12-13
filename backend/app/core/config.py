from functools import lru_cache

from pydantic import Field, field_validator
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

    # Cache (Redis) & Resilience / Gateway Policies
    REDIS_URL: str = ""
    INSTANCE_ID: str = ""
    TRUSTED_PROXIES: str = "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
    MAX_REQUEST_BODY_BYTES: int = 2_097_152
    MAX_UPLOAD_BODY_BYTES: int = 89_128_960
    RATE_LIMIT_ENABLED: bool = True
    CACHE_CATALOG_TTL_SECONDS: int = 300
    CACHE_PRODUCT_TTL_SECONDS: int = 120
    CIRCUIT_FAILURE_THRESHOLD: int = 5
    CIRCUIT_RECOVERY_SECONDS: int = 30
    CIRCUIT_HALF_OPEN_MAX_CALLS: int = 2

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+psycopg://" + value.removeprefix("postgres://")
            if value.startswith("postgresql://"):
                return "postgresql+psycopg://" + value.removeprefix("postgresql://")
        return value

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
