"""Application settings loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Where SQLite lives and any other mutable state.
    data_dir: Path = Path("./data")

    # Stockfish binary location. Default matches Debian apt package.
    stockfish_path: str = "/usr/games/stockfish"

    # Engine resource allocation (per engine instance).
    engine_threads: int = 2
    engine_hash_mb: int = 128

    # Concurrent analysis jobs.
    engine_pool_size: int = 2

    # Where frontend build output is mounted (set in Dockerfile).
    frontend_dist: Path = Path("./frontend_dist")

    # CORS origins for local development.
    cors_origins: list[str] = ["http://localhost:5173"]

    @property
    def db_path(self) -> Path:
        return self.data_dir / "chess.db"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    return s
