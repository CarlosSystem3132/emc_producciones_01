"""Configuración central de la aplicación.

Los valores provienen SOLO de variables de entorno (AGENTS.md regla 9).
Ver docs/08 §5 para el listado completo de variables por entorno.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Ajustes cargados desde el entorno (y opcionalmente un archivo .env local)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Base de datos
    database_url: str = "postgresql+asyncpg://emc:emc@localhost:5432/emc"

    # Autenticación (obligatorias en producción; valores por defecto solo para desarrollo)
    jwt_secret: str = Field(default="dev-only-jwt-secret-cambiar")
    internal_api_key: str = Field(default="dev-only-internal-key-cambiar")
    signing_secret: str = Field(default="dev-only-signing-secret-cambiar")

    # Sesión
    jwt_access_minutes: int = 15
    refresh_days: int = 14
    lockout_minutes: int = 15
    refresh_cookie_name: str = "emc_refresh"
    refresh_cookie_path: str = "/"
    cookie_domain: str = ""
    cookie_secure: bool = False

    # URLs y CORS
    allowed_origins: str = ""
    public_site_url: str = ""
    panel_url: str = ""
    api_url: str = ""

    # Protección pública (Fase 2)
    turnstile_secret: str = ""

    # n8n (Fase 2)
    n8n_webhook_base_url: str = ""
    n8n_webhook_secret: str = ""

    # Router de IA (Fase 4)
    gemini_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""

    # Archivos S3/R2 (Fase 2+)
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_key: str = ""
    s3_secret: str = ""

    # Observabilidad y ejecución
    sentry_dsn: str = ""
    tz: str = "America/La_Paz"
    environment: str = "desarrollo"
    log_level: str = "INFO"

    @property
    def cors_origins(self) -> list[str]:
        """Orígenes permitidos separados por coma en `ALLOWED_ORIGINS`."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"produccion", "production", "prod"}


@lru_cache
def get_settings() -> Settings:
    """Instancia única de configuración (se limpia la caché en las pruebas)."""
    return Settings()
