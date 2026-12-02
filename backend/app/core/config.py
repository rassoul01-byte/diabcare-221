from __future__ import annotations

from pydantic import field_validator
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
    # chaque nouveau compte patient doit être validé par un administrateur avant la première connexion
    validation_comptes: bool = True
    admin_mfa: bool = True                 # code à usage unique exigé à la connexion des administrateurs
    upload_dir: str = "uploads"            # justificatifs (hors racine web, servis aux seuls admins)
    upload_max_mo: int = 4                 # < 4,5 Mo : limite des requêtes relayées par Vercel
    # En dev, les OTP sont renvoyés dans la réponse pour faciliter les tests (jamais en prod)
    expose_otp: bool = True
    # Adresse publique de l'application (liens dans les e-mails)
    public_url: str = ""
    # Envoi réel des e-mails (ex. Brevo : smtp-relay.brevo.com:587). Vide = envoi simulé.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "DiabCare 221 <no-reply@diabcare221.sn>"
    # Premier administrateur créé au démarrage s'il n'existe pas (hébergeur sans terminal, ex. Render gratuit).
    # Le compte reçoit un mot de passe aléatoire inconnu : on le définit avec « Mot de passe oublié ».
    bootstrap_admin_email: str = ""

    @field_validator("database_url")
    @classmethod
    def _driver_psycopg(cls, v: str) -> str:
        # Neon, Render, Supabase… fournissent « postgres:// » ou « postgresql:// » : on impose le pilote psycopg 3
        for prefixe in ("postgres://", "postgresql://"):
            if v.startswith(prefixe):
                return "postgresql+psycopg://" + v[len(prefixe):]
        return v


settings = Settings()

if settings.env == "prod":
    # Garde-fous : l'application refuse de démarrer en production avec une configuration dangereuse
    _faibles = {"dev-secret-change-me-please-32-bytes-min", "change-me-with-a-long-random-secret",
                "remplacer-par-une-valeur-aleatoire-de-64-caracteres"}
    if settings.jwt_secret in _faibles or len(settings.jwt_secret) < 32:
        raise RuntimeError("DIABCARE_JWT_SECRET doit être une valeur aléatoire d'au moins 32 caractères en production")
    if settings.sms_gateway_secret in {"dev-sms-secret", "change-me"}:
        raise RuntimeError("DIABCARE_SMS_GATEWAY_SECRET doit être changé en production")
    settings.expose_otp = False
