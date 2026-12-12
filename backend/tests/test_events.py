from datetime import timedelta

import pytest


def test_event_reads_require_a_valid_token(client):
    assert client.get("/api/events").status_code == 401
    assert (
        client.get("/api/events/search", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )


def test_only_admins_can_create_update_delete_or_list_past_events(client, member, event):
    _, payload = event
    event_id = event[0]["id"]
    assert client.post("/api/events", json=payload, headers=member).status_code == 403
    details = {key: val for key, val in payload.items() if key != "seats_available"}
    assert client.put(f"/api/events/{event_id}", json=details, headers=member).status_code == 403
    assert client.delete(f"/api/events/{event_id}", headers=member).status_code == 403
    assert client.get("/api/events?include_past=true", headers=member).status_code == 403


def test_admin_can_create_update_and_delete_an_event(client, admin, member, event):
    created, payload = event
    assert created["code"] == "LATE-SET"
    assert created["seats_available"] == 2
    assert created["ticket_price"] == "49.95"
    event_id = created["id"]
    details = {key: val for key, val in payload.items() if key != "seats_available"}
    updated = client.put(
        f"/api/events/{event_id}", json={**details, "venue": "New Hall"}, headers=admin
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["venue"] == "New Hall"
    assert updated.json()["seats_available"] == 2

    assert client.delete(f"/api/events/{event_id}", headers=admin).status_code == 204
    assert client.get("/api/events", headers=member).json() == []
    assert client.get("/api/events/search?name=late", headers=member).json() == []


def test_duplicate_codes_are_rejected_on_create_and_update(client, admin, event):
    original, payload = event
    duplicate = client.post("/api/events", json={**payload, "code": "LATE-set"}, headers=admin)
    assert duplicate.status_code == 409
    assert "event code" in duplicate.json()["detail"].lower()

    second = client.post("/api/events", json={**payload, "code": "SECOND-EVENT"}, headers=admin)
    assert second.status_code == 201
    details = {key: val for key, val in payload.items() if key != "seats_available"}
    event_id = second.json()["id"]
    assert client.put(f"/api/events/{event_id}", json=details, headers=admin).status_code == 409
    assert {row["code"] for row in client.get("/api/events", headers=admin).json()} == {
        original["code"],
        "SECOND-EVENT",
    }


def test_only_upcoming_events_are_listed_in_chronological_order(
    client, admin, member, clock, event
):
    future, payload = event
    past = client.post(
        "/api/events",
        json={**payload, "code": "PAST", "starts_at": (clock.now - timedelta(hours=1)).isoformat()},
        headers=admin,
    )
    assert past.status_code == 201
    earlier = client.post(
        "/api/events",
        json={
            **payload,
            "code": "EARLIER",
            "starts_at": (clock.now + timedelta(hours=1)).isoformat(),
        },
        headers=admin,
    )
    assert earlier.status_code == 201
    ids = [row["id"] for row in client.get("/api/events", headers=member).json()]
    assert ids == [earlier.json()["id"], future["id"]]
    assert len(client.get("/api/events?include_past=true", headers=admin).json()) == 3


def test_event_search_combines_name_venue_category_dates_and_price(client, admin, member, event):
    expected, payload = event
    another = {
        **payload,
        "code": "DESIGN",
        "name": "Design Forum",
        "venue": "Central Hall",
        "category": "Conference",
        "ticket_price": "60.00",
    }
    assert client.post("/api/events", json=another, headers=admin).status_code == 201
    params = {
        "name": "late",
        "venue": "annex",
        "category": "concert",
        "date_from": payload["starts_at"],
        "date_to": payload["starts_at"],
        "price_min": "49.95",
        "price_max": "49.95",
    }
    for key, value in params.items():
        result = client.get("/api/events/search", params={key: value}, headers=member)
        assert result.status_code == 200, result.text
        result_ids = [row["id"] for row in result.json()]
        assert expected["id"] in result_ids
        if key not in {"date_from", "date_to", "price_min"}:
            assert result_ids == [expected["id"]]
    assert client.get("/api/events/search", params=params, headers=member).json() == [expected]
    assert client.get("/api/events/search?name=%25", headers=member).json() == []


@pytest.mark.parametrize(
    "parameters",
    [
        {"price_min": "50", "price_max": "10"},
        {"price_min": "-1"},
        {"date_from": "2032-01-03T00:00:00Z", "date_to": "2032-01-02T00:00:00Z"},
        {"date_to": "2032-01-02T00:00:00"},
    ],
)
def test_invalid_search_ranges_are_rejected(client, member, parameters):
    assert client.get("/api/events/search", params=parameters, headers=member).status_code == 422


def test_event_requires_an_explicit_timezone(client, admin, event):
    _, payload = event
    response = client.post(
        "/api/events",
        json={**payload, "code": "NO-ZONE", "starts_at": "2032-02-04T17:00:00"},
        headers=admin,
    )
    assert response.status_code == 422
