"""Configuración central de la aplicación.

Todas las variables se leen del fichero .env (o de variables de entorno con el
mismo nombre). El prefijo de las variables es el nombre del campo en mayúsculas,
por ejemplo DB_URL, EXTERNAL_AUTH_URL o JWT_SECRET.
"""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Aplicación
    app_name: str = "Tajamar CampusFlow API"
    app_version: str = "1.0.0"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"

    # Base de datos. En producción:
    # mssql+pyodbc://usuario:password@servidor/TajamarCampusFlow?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes
    db_url: str = Field(min_length=1, repr=False)
    db_echo: bool = False
    auto_create_tables: bool = False
    seed_catalogos: bool = True

    # Autenticación externa de Tajamar
    external_auth_url: str = (
        "https://apicharlasalumnostajamartesting2026.azurewebsites.net/api/Auth/Login"
    )
    external_auth_timeout: float = Field(default=10.0, gt=0, le=60)

    # Sincronización administrativa con la API externa de Tajamar
    external_api_base_url: str = "https://apicharlasalumnostajamartesting2026.azurewebsites.net"
    external_sync_username: str = ""
    external_sync_password: str = Field(default="", repr=False)
    external_sync_enabled: bool = False

    # JWT propio de CampusFlow
    jwt_secret: str = Field(min_length=32, repr=False)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=480, gt=0)

    # CORS (lista separada por comas)
    cors_origins: str = "http://localhost:4200,http://127.0.0.1:4200"

    # Frontend Angular compilado (ruta local o absoluta)
    frontend_dist_dir: str = "frontend/dist/frontend/browser"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origen.strip() for origen in self.cors_origins.split(",") if origen.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
