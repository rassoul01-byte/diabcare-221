from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="DIABCARE_", extra="ignore")

    env: str = "dev"  # dev | test | prod
    database_url: str = "postgresql+psycopg://postgres@127.0.0.1:5433/diabcare"
    jwt_secret: str = "dev-secret-change-me-please-32-bytes-min"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    otp_minutes: int = 10
    otp_max_essais: int = 3
    reset_minutes: int = 30
    lock_after_failures: int = 5
    lock_minutes: int = 15
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    sms_gateway_secret: str = "dev-sms-secret"
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 20
    prise_oubli_heures: int = 6
    escalade_minutes: int = 15
    scheduler_enabled: bool = True
    admin_mfa: bool = True                 # code à usage unique exigé à la connexion des administrateurs
    upload_dir: str = "uploads"            # justificatifs (hors racine web, servis aux seuls admins)
    upload_max_mo: int = 5
    # En dev, les OTP sont renvoyés dans la réponse pour faciliter les tests (jamais en prod)
    expose_otp: bool = True


settings = Settings()
