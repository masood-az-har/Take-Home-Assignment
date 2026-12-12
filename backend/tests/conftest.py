import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config import ENV_FILE, Settings
from app.db import Base
from app.main import create_app


@pytest.fixture(scope="session")
def settings():
    url = os.getenv("TEST_DATABASE_URL") or dotenv_values(ENV_FILE).get("TEST_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_DATABASE_URL to a dedicated MySQL database ending in _test.")
    parsed = make_url(url)
    if parsed.get_backend_name() != "mysql" or not (parsed.database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must point to a MySQL database ending in _test.")
    return Settings(_env_file=None, database_url=url, jwt_secret="doorlight-test-key-" * 3)


@pytest.fixture(scope="session")
def database(settings):
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def client(settings, database):
    with database.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())

    with TestClient(create_app(settings)) as test_client:
        yield test_client
