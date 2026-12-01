"""Integration tests against a real PostgreSQL.

    docker compose up -d postgres
    LAF_TEST_DATABASE_URL=postgresql+psycopg://laf:<POSTGRES_PASSWORD>@127.0.0.1:5433/laf_test pytest tests/integration

The database is created if missing and migrated with Alembic before the tests.
"""
import os
import pathlib

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.shared.db import Base, load_models, make_session_factory

URL = os.environ.get("LAF_TEST_DATABASE_URL")
BACKEND = pathlib.Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(not URL, reason="LAF_TEST_DATABASE_URL is not set")


def _create_database(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        if not c.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": target.database}):
            c.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def migrated_url():
    if not URL:
        pytest.skip("LAF_TEST_DATABASE_URL is not set")
    _create_database(URL)
    engine = create_engine(URL)
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    cfg.set_main_option("sqlalchemy.url", URL.replace("%", "%%"))
    command.upgrade(cfg, "head")
    return URL


@pytest.fixture
def factory(migrated_url):
    load_models()
    f = make_session_factory(migrated_url, create_schema=False)
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with f() as s, s.begin():
        s.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    return f
