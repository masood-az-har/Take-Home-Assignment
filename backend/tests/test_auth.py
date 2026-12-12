import pytest
from fastapi.testclient import TestClient

from app.main import create_app

CREDENTIALS = {"email": "reader@example.com", "password": "a-long-local-password"}


@pytest.fixture
def validation_client(settings):
    with TestClient(create_app(settings)) as client:
        yield client


def test_register_and_login(client):
    registration = client.post("/api/auth/register", json=CREDENTIALS)
    assert registration.status_code == 201, registration.text
    account = registration.json()
    assert account["access_token"]
    assert account["token_type"] == "bearer"
    assert account["user"] == {
        "id": account["user"]["id"],
        "email": CREDENTIALS["email"],
        "is_admin": False,
    }

    login = client.post("/api/auth/login", json={**CREDENTIALS, "email": "READER@example.com"})
    assert login.status_code == 200, login.text
    assert login.json()["user"] == account["user"]
    assert login.json()["access_token"]


def test_duplicate_email_is_rejected(client):
    assert client.post("/api/auth/register", json=CREDENTIALS).status_code == 201

    duplicate = client.post(
        "/api/auth/register", json={**CREDENTIALS, "email": "READER@EXAMPLE.COM"}
    )
    assert duplicate.status_code == 409
    assert "email" in duplicate.json()["detail"].lower()


@pytest.mark.parametrize("email", [CREDENTIALS["email"], "unknown@example.com"])
def test_invalid_login_uses_same_response_for_existing_and_unknown_email(client, email):
    assert client.post("/api/auth/register", json=CREDENTIALS).status_code == 201

    response = client.post("/api/auth/login", json={"email": email, "password": "incorrect"})
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json() == {"detail": "Invalid email or password."}


@pytest.mark.parametrize(
    "fields",
    [{"email": "invalid"}, {"password": "short"}, {"is_admin": True}],
)
def test_registration_rejects_invalid_input_and_admin_escalation(client, fields):
    response = client.post("/api/auth/register", json={**CREDENTIALS, **fields})
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("action", "password", "error_type"),
    [
        ("register", "secret!", "string_too_short"),
        ("login", "a-private-password" * 8, "string_too_long"),
    ],
)
def test_password_validation_does_not_disclose_input(
    validation_client, action, password, error_type
):
    response = validation_client.post(
        f"/api/auth/{action}", json={**CREDENTIALS, "password": password}
    )

    assert response.status_code == 422
    assert password not in response.text
    [error] = response.json()["detail"]
    assert set(error) == {"loc", "msg", "type"}
    assert error["loc"] == ["body", "password"]
    assert error["type"] == error_type
    assert "characters" in error["msg"]


def test_extra_field_validation_does_not_disclose_unknown_name_or_value(validation_client):
    unknown_name = "sensitive-field-name"
    unknown_value = "sensitive-field-value"
    response = validation_client.post(
        "/api/auth/register", json={**CREDENTIALS, unknown_name: unknown_value}
    )

    assert response.status_code == 422
    assert unknown_name not in response.text
    assert unknown_value not in response.text
    [error] = response.json()["detail"]
    assert error == {
        "loc": ["body"],
        "msg": "Extra inputs are not permitted",
        "type": "extra_forbidden",
    }


def test_email_validation_does_not_disclose_rejected_characters(validation_client):
    response = validation_client.post(
        "/api/auth/register", json={**CREDENTIALS, "email": "reader@exam]ple.com"}
    )

    assert response.status_code == 422
    assert "reader@exam]ple.com" not in response.text
    [error] = response.json()["detail"]
    assert error == {
        "loc": ["body", "email"],
        "msg": "Enter a valid email address.",
        "type": "value_error",
    }
