"""Live PostgreSQL smoke test — runs automatically once PostgreSQL is installed and running."""

from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import URL, create_engine, delete, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base, check_db_connection
from app.models.document import Document
from app.models import requirement as _requirement  # noqa: F401

BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = BACKEND_DIR / ".env"


def _get_postgres_engine():
    if not ENV_PATH.exists():
        return None
    env = dotenv_values(ENV_PATH)
    if not env.get("POSTGRES_DB") or not env.get("POSTGRES_USER") or not env.get("POSTGRES_PASSWORD"):
        return None

    url = URL.create(
        drivername="postgresql+psycopg",
        username=env["POSTGRES_USER"],
        password=env["POSTGRES_PASSWORD"],
        host=env.get("POSTGRES_HOST", "127.0.0.1"),
        port=int(env.get("POSTGRES_PORT", "5432")),
        database=env["POSTGRES_DB"],
    )
    return create_engine(url, pool_pre_ping=True)


def test_postgres_live_schema_and_constraints():
    pg_engine = _get_postgres_engine()
    if pg_engine is None:
        pytest.skip("backend/.env PostgreSQL credentials not configured.")

    try:
        assert check_db_connection(pg_engine) is True
    except OperationalError:
        pg_engine.dispose()
        pytest.skip("PostgreSQL server is not reachable yet.")

    try:
        Base.metadata.create_all(bind=pg_engine)
        PgSession = sessionmaker(autocommit=False, autoflush=False, bind=pg_engine)
        names = ["pgtest_live_pdf.pdf", "pgtest_live_bad.zip"]

        with PgSession() as session:
            try:
                session.add(
                    Document(
                        original_filename="sample_srs.pdf",
                        stored_filename="pgtest_live_pdf.pdf",
                        file_type="PDF",
                        file_size=512,
                        file_path="uploads/pgtest_live_pdf.pdf",
                        validation_status="accepted",
                        extraction_status="extracted",
                        extracted_text="FR-001: The system shall work.",
                    )
                )
                session.commit()

                saved = session.scalar(
                    select(Document).where(Document.stored_filename == "pgtest_live_pdf.pdf")
                )
                assert saved is not None and saved.validation_status == "accepted"

                session.add(
                    Document(
                        original_filename="bad.zip",
                        stored_filename="pgtest_live_bad.zip",
                        file_type="ZIP",
                        file_size=128,
                        file_path="uploads/pgtest_live_bad.zip",
                    )
                )
                with pytest.raises(IntegrityError):
                    session.commit()
                session.rollback()
            finally:
                session.execute(delete(Document).where(Document.stored_filename.in_(names)))
                session.commit()
    finally:
        pg_engine.dispose()
