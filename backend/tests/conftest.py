import os
import tempfile
from pathlib import Path

# Point app-level startup config at an isolated temporary directory before app imports.
_TEST_BOOTSTRAP_DIR = Path(tempfile.mkdtemp(prefix="vetra_pytest_bootstrap_"))
os.environ.setdefault(
    "VETRA_DATABASE_URL",
    f"sqlite:///{(_TEST_BOOTSTRAP_DIR / 'bootstrap.db').as_posix()}",
)
os.environ.setdefault("VETRA_UPLOAD_DIR", str(_TEST_BOOTSTRAP_DIR / "uploads"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database.connection import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import document as _document  # noqa: E402, F401
from app.models import requirement as _requirement  # noqa: E402, F401
from app.utils.file_utils import get_upload_dir  # noqa: E402


@pytest.fixture()
def test_env(tmp_path: Path):
    """Provide an isolated SQLite DB (FK cascades enabled), upload dir, and TestClient."""
    db_path = tmp_path / "test_vetra.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_get_upload_dir() -> Path:
        return upload_dir

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_upload_dir] = override_get_upload_dir

    with TestClient(app) as client:
        yield client, upload_dir, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
