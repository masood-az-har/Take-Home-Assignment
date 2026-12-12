import pytest

CREDENTIALS = {"email": "reader@example.com", "password": "a-long-local-password"}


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
