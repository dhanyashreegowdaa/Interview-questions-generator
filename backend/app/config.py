"""
Central configuration – reads from environment variables / .env file.
"""
from __future__ import annotations

from functools import lru_cache

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    # ── OpenAI ──────────────────────────────────────────────────────────────
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"  # cheap + fast; swap to gpt-4o for top quality

    # ── App ─────────────────────────────────────────────────────────────────
    app_name: str = "AI Resume Interview Generator"
    debug: bool = False

    # Stored as a plain string to avoid pydantic-settings v2 auto-JSON-decode issues.
    # In .env use: ALLOWED_ORIGINS_RAW=http://localhost:5173,http://localhost:3000
    allowed_origins_raw: str = "http://localhost:5173,http://localhost:8080,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:8080"

    # ── Limits ──────────────────────────────────────────────────────────────
    max_file_size_mb: int = 10
    max_resume_chars: int = 15_000

    @property
    def allowed_origins(self) -> list[str]:
        """Returns allowed origins as a list, parsed from the comma-separated string."""
        return [o.strip() for o in self.allowed_origins_raw.split(",") if o.strip()]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
