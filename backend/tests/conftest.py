import os
import subprocess
import sys
from pathlib import Path

import pytest

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://datapilot:datapilot@localhost:5440/datapilot_test"
)
# Must be set before the app is imported.
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["ALEMBIC_DATABASE_URL"] = TEST_DB_URL
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-use-0123456789")

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Run the real migrations against a clean schema (this also tests the migration)."""
    from sqlalchemy import create_engine, text

    eng = create_engine(TEST_DB_URL)
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)
    yield
    eng.dispose()


@pytest.fixture(autouse=True)
def clean_tables(migrated_db):
    from sqlalchemy import create_engine, text

    eng = create_engine(TEST_DB_URL)
    with eng.begin() as c:
        c.execute(text("TRUNCATE users, datasets, dataset_columns, analysis_jobs, analysis_results CASCADE"))
    eng.dispose()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
