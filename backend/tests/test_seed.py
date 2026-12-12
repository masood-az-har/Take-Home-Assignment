import os
import subprocess
import sys

import pytest


@pytest.fixture
def seed_cli(client, database):
    def run(*args):
        env = {
            **os.environ,
            "DATABASE_URL": database.url.render_as_string(hide_password=False),
            "JWT_SECRET": "doorlight-seed-test-" * 3,
            "DOORLIGHT_ADMIN_PASSWORD": "local-test-operator-password",
        }
        return subprocess.run(
            [sys.executable, "-m", "app.seed", *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
            timeout=20,
        )

    return run


def test_seed_creates_an_admin_who_can_sign_in(client, seed_cli):
    result = seed_cli("--admin-email", "operator@example.com")
    assert result.returncode == 0, result.stderr
    response = client.post(
        "/api/auth/login",
        json={"email": "operator@example.com", "password": "local-test-operator-password"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["is_admin"] is True


def test_seed_refuses_to_promote_an_existing_customer(client, seed_cli):
    credentials = {"email": "customer@example.com", "password": "customer-test-password"}
    assert client.post("/api/auth/register", json=credentials).status_code == 201
    result = seed_cli("--admin-email", credentials["email"])
    assert result.returncode != 0
    assert "already belongs to a customer" in result.stderr
    assert client.post("/api/auth/login", json=credentials).json()["user"]["is_admin"] is False


def test_demo_seed_is_idempotent_and_includes_a_sold_out_event(client, member, seed_cli):
    result = seed_cli("--demo")
    assert result.returncode == 0, result.stderr
    first = client.get("/api/events", headers=member).json()
    assert len(first) >= 3
    assert any(event["seats_available"] == 0 for event in first)
    again = seed_cli("--demo")
    assert again.returncode == 0, again.stderr
    assert client.get("/api/events", headers=member).json() == first
