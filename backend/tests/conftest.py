import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.auth import issue_token
from app.config import ENV_FILE, Settings
from app.db import Base
from app.main import create_app
from app.models import User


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


@pytest.fixture
def clock(client):
    time = SimpleNamespace(now=datetime(2032, 2, 4, 12, tzinfo=UTC))
    client.app.state.clock = lambda: time.now
    return time


@pytest.fixture
def account(client, database):
    def create(email, *, is_admin=False):
        with Session(database, expire_on_commit=False) as session:
            user = User(email=email, is_admin=is_admin, password_hash="unused-test-hash")
            session.add(user)
            session.commit()
        request = Request({"type": "http", "app": client.app})
        return {"Authorization": f"Bearer {issue_token(user, request).access_token}"}

    return create


@pytest.fixture
def admin(account):
    return account("admin@example.com", is_admin=True)


@pytest.fixture
def member(account):
    return account("member@example.com")


@pytest.fixture
def event(client, admin, clock):
    payload = {
        "code": "late-set",
        "name": "The Late Set",
        "venue": "The Studio Annex",
        "category": "Concert",
        "starts_at": (clock.now + timedelta(days=2)).isoformat(),
        "ticket_price": "49.95",
        "seats_available": 2,
    }
    response = client.post("/api/events", json=payload, headers=admin)
    assert response.status_code == 201, response.text
    return response.json(), payload
