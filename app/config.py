"""Cấu hình đọc từ biến môi trường (xem .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv(Path(".env"))


@dataclass(frozen=True)
class Settings:
    database_url: str
    session_secret: str
    secret_key_file: Path
    storage_dir: Path


def get_settings() -> Settings:
    return Settings(
        database_url=os.environ.get("DATABASE_URL", "sqlite:///./data/ptxnc.db"),
        session_secret=os.environ.get("SESSION_SECRET", "dev-only-change-me"),
        secret_key_file=Path(os.environ.get("SECRET_KEY_FILE", "./secret.key")),
        storage_dir=Path(os.environ.get("STORAGE_DIR", "./storage")),
    )
