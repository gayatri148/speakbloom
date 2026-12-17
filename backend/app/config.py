"""Application configuration loaded from backend/.env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    allowed_models: list[str]
    database_path: Path
    max_audio_bytes: int
    daily_request_limit: int
    rate_limit_per_minute: int
    cors_origins: list[str]

    @property
    def has_live_gemini_key(self) -> bool:
        key = self.gemini_api_key.strip()
        return bool(key) and key != "your_gemini_api_key_here"


def get_settings() -> Settings:
    db_raw = os.getenv("DATABASE_PATH", "speakbloom.db")
    db_path = Path(db_raw)
    if not db_path.is_absolute():
        db_path = BACKEND_DIR / db_path

    max_mb = int(os.getenv("MAX_AUDIO_MB", "15"))
    origins_raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    cors_origins = [o.strip() for o in origins_raw.split(",") if o.strip()]
    allowed_models = [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-2.5-pro",
    ]
    default_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if default_model == "gemini-2.5-flash":
        default_model = "gemini-3.5-flash-lite"
    if default_model not in allowed_models:
        allowed_models.insert(0, default_model)

    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=default_model,
        allowed_models=allowed_models,
        database_path=db_path,
        max_audio_bytes=max_mb * 1024 * 1024,
        daily_request_limit=int(os.getenv("DAILY_REQUEST_LIMIT", "100")),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "30")),
        cors_origins=cors_origins,
    )
