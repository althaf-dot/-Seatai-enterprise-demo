from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("SEATAI_DATA_DIR", "data")).resolve())
    frontend_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("SEATAI_FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend")
        ).resolve()
    )
    max_upload_bytes: int = field(default_factory=lambda: _int_env("SEATAI_MAX_UPLOAD_BYTES", 25 * 1024 * 1024))
    max_image_pixels: int = field(default_factory=lambda: _int_env("SEATAI_MAX_IMAGE_PIXELS", 40_000_000))
    max_render_pixels: int = field(default_factory=lambda: _int_env("SEATAI_MAX_RENDER_PIXELS", 25_000_000))
    max_pdf_pages: int = field(default_factory=lambda: _int_env("SEATAI_MAX_PDF_PAGES", 100))
    database_url: str | None = field(
        default_factory=lambda: os.getenv("DATABASE_URL") or os.getenv("SEATAI_DATABASE_URL")
    )
    max_workers: int = field(default_factory=lambda: max(1, _int_env("SEATAI_MAX_WORKERS", 2)))
    api_key: str | None = field(default_factory=lambda: os.getenv("SEATAI_API_KEY") or None)
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip()
            for origin in os.getenv("SEATAI_CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
            if origin.strip()
        )
    )
