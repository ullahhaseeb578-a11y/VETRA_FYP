"""Environment-driven configuration for the VETRA backend (Iterations 1-2)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = BASE_DIR / ".env"

# Load backend/.env without overriding already-set environment variables
# (so pytest, Docker, and CI overrides take precedence).
load_dotenv(dotenv_path=ENV_PATH, override=False)

DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
DEFAULT_MAX_FILE_SIZE_MB = 50


def get_upload_dir() -> Path:
    """Return the resolved directory where uploaded SRS files are stored."""
    configured = os.getenv("VETRA_UPLOAD_DIR", "").strip()
    upload_dir = Path(configured) if configured else BASE_DIR / "uploads"
    return upload_dir.resolve()


def get_max_file_size_mb() -> int:
    """Return the configured max upload size in MB (default: 50 MB)."""
    raw = os.getenv("VETRA_MAX_FILE_SIZE_MB", str(DEFAULT_MAX_FILE_SIZE_MB)).strip()
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_MAX_FILE_SIZE_MB
    return value if value > 0 else DEFAULT_MAX_FILE_SIZE_MB


def get_max_file_size_bytes() -> int:
    """Return the configured max upload size in bytes."""
    return get_max_file_size_mb() * 1024 * 1024


def get_cors_origins() -> list[str]:
    """Return allowed CORS origins from VETRA_CORS_ORIGINS (comma-separated)."""
    raw = os.getenv("VETRA_CORS_ORIGINS", "").strip()
    if not raw:
        return list(DEFAULT_ALLOWED_ORIGINS)
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or list(DEFAULT_ALLOWED_ORIGINS)
