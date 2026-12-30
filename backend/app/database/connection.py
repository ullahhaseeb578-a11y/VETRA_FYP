import os

from collections.abc import Generator

from fastapi import HTTPException, status
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import ENV_PATH  # noqa: F401 (ensures .env is loaded first)


def build_database_url() -> str | URL:
    """Resolve the primary SQLAlchemy database URL from environment variables.

    Priority:
    1. VETRA_DATABASE_URL (used for explicit overrides and isolated automated tests)
    2. DATABASE_URL
    3. POSTGRES_* variables (built safely via SQLAlchemy URL.create)

    No silent fallback to SQLite is performed when PostgreSQL settings are missing.
    """
    explicit_url = os.getenv("VETRA_DATABASE_URL") or os.getenv("DATABASE_URL")
    if explicit_url:
        return explicit_url.strip()

    host = os.getenv("POSTGRES_HOST", "127.0.0.1").strip()
    port_raw = os.getenv("POSTGRES_PORT", "5432").strip()
    database = os.getenv("POSTGRES_DB", "").strip()
    username = os.getenv("POSTGRES_USER", "").strip()
    password = os.getenv("POSTGRES_PASSWORD", "")

    missing = [
        name
        for name, value in (
            ("POSTGRES_DB", database),
            ("POSTGRES_USER", username),
            ("POSTGRES_PASSWORD", password),
        )
        if not value
    ]
    if missing:
        missing_list = ", ".join(missing)
        raise RuntimeError(
            f"Missing required PostgreSQL environment variable(s): {missing_list}. "
            "Configure backend/.env (see backend/.env.example) or set DATABASE_URL."
        )

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise RuntimeError(f"Invalid POSTGRES_PORT value: {port_raw!r}. Must be an integer.") from exc

    return URL.create(
        drivername="postgresql+psycopg",
        username=username,
        password=password,
        host=host,
        port=port,
        database=database,
    )


def _create_app_engine(db_url: str | URL) -> Engine:
    url_str = str(db_url)
    if url_str.startswith("sqlite"):
        return create_engine(db_url, connect_args={"check_same_thread": False})
    return create_engine(db_url, pool_pre_ping=True)


DATABASE_URL = build_database_url()
engine = _create_app_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def handle_db_error(exc: SQLAlchemyError, default_detail: str) -> HTTPException:
    """Convert SQLAlchemy errors into safe, user-facing HTTP errors (SEC-05)."""
    if isinstance(exc, OperationalError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is currently unavailable. Please verify PostgreSQL is running.",
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=default_detail,
    )


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and always close it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection(target_engine: Engine | None = None) -> bool:
    """Verify live connectivity to the configured database."""
    eng = target_engine or engine
    with eng.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True


def init_db() -> None:
    """Create database tables if they do not already exist (non-destructive)."""
    from app.models import document as _document  # noqa: F401
    from app.models import requirement as _requirement  # noqa: F401

    Base.metadata.create_all(bind=engine)
