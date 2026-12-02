from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8000
    data_dir: str = "./data"
    secret_key: str = "dev-secret-change-in-production-mdhub-key-32bytes"
    session_expire_hours: int = 168
    admin_user: str = "admin"
    admin_password: str = "admin123"
    admin_display_name: str = "Administrador"
    max_upload_mb: int = 500

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        return p.resolve() if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def db_path(self) -> Path:
        return self.data_path / "app.db"

    @property
    def blobs_path(self) -> Path:
        return self.data_path / "storage" / "blobs"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
