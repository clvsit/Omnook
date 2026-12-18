import json
import os
from functools import lru_cache
from pathlib import Path
from tempfile import gettempdir

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SERVER_DIR.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=SERVER_DIR / ".env",
        env_prefix="BOOKLIGHT_",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Booklight"
    app_version: str = "0.2.0"
    environment: str = "local"
    debug: bool = False
    log_level: str = "INFO"

    data_dir: Path = PROJECT_ROOT / "data" / "booklight"
    database_url: str = ""
    auto_migrate: bool = True
    max_upload_size: int = 100 * 1024 * 1024

    ai_provider: str = "grok"
    ai_timeout_seconds: int = 120
    ai_max_concurrency: int = 1
    ai_context_paragraphs: int = 10
    ai_context_characters: int = 16_000
    ai_runtime_dir: Path = Path(gettempdir()) / "booklight-ai-runtime"
    grok_home: Path = Field(default_factory=lambda: Path(os.environ.get("GROK_HOME") or Path.home() / ".grok"))
    grok_model: str | None = "grok-4.5"
    grok_executable: Path | None = None
    http_proxy: str | None = None

    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ]
    )


def _proxy_from_model_config() -> str | None:
    path = PROJECT_ROOT / "model-config.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    value = (data.get("booklight") or {}).get("httpProxy")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    if not settings.database_url:
        db_path = (settings.data_dir / "booklight.db").as_posix()
        settings.database_url = f"sqlite+aiosqlite:///{db_path}"
    if not (settings.http_proxy or "").strip():
        settings.http_proxy = (
            os.environ.get("BOOKLIGHT_HTTP_PROXY")
            or os.environ.get("HTTPS_PROXY")
            or os.environ.get("HTTP_PROXY")
            or os.environ.get("ALL_PROXY")
            or _proxy_from_model_config()
            or "http://127.0.0.1:7890"
        )
    return settings
