from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def available_seats(client, admin, event_id):
    rows = client.get("/api/events?include_past=true", headers=admin).json()
    return next(row["seats_available"] for row in rows if row["id"] == event_id)


def test_booking_reduces_inventory_and_stores_price_and_owner(
    client, member, admin, account, event, clock
):
    created, payload = event
    event_id = created["id"]
    booked = client.post(f"/api/events/{event_id}/book", json={"tickets": 2}, headers=member)
    assert booked.status_code == 201, booked.text
    record = booked.json()
    assert record["event_id"] == event_id
    assert record["event"]["name"] == created["name"]
    assert record["tickets"] == 2
    assert record["unit_price"] == "49.95"
    assert record["total_price"] == "99.90"
    assert record["status"] == "confirmed"
    assert datetime.fromisoformat(record["booked_at"]) == clock.now
    assert available_seats(client, admin, event_id) == 0

    details = {key: val for key, val in payload.items() if key != "seats_available"}
    assert (
        client.put(
            f"/api/events/{event_id}", json={**details, "ticket_price": "75.00"}, headers=admin
        ).status_code
        == 200
    )
    assert client.get("/api/bookings/me", headers=member).json() == [record]
    other = account("someone-else@example.com")
    assert client.get("/api/bookings/me", headers=other).json() == []


@pytest.mark.parametrize("tickets", [0, -1, 1.5, "2", True, None])
def test_invalid_ticket_count_is_rejected_without_mutation(client, member, admin, event, tickets):
    event_id = event[0]["id"]
    result = client.post(f"/api/events/{event_id}/book", json={"tickets": tickets}, headers=member)
    assert result.status_code == 422
    assert available_seats(client, admin, event_id) == 2
    assert client.get("/api/bookings/me", headers=member).json() == []


def test_cannot_book_more_seats_than_available(client, member, admin, event):
    event_id = event[0]["id"]
    result = client.post(f"/api/events/{event_id}/book", json={"tickets": 3}, headers=member)
    assert result.status_code == 409
    assert "available" in result.json()["detail"].lower()
    assert available_seats(client, admin, event_id) == 2
    assert client.get("/api/bookings/me", headers=member).json() == []


def test_stale_booking_quote_requires_reconfirmation_without_deducting_seats(
    client, member, admin, event
):
    current, payload = event
    event_id = current["id"]
    path = f"/api/events/{event_id}"
    details = {key: val for key, val in payload.items() if key != "seats_available"}
    assert (
        client.put(path, json={**details, "ticket_price": "75.00"}, headers=admin).status_code
        == 200
    )

    original = client.post(
        f"{path}/book", json={"tickets": 2, "expected_unit_price": "49.95"}, headers=member
    )
    assert original.status_code == 409, original.text
    assert original.json()["detail"] == {
        "code": "ticket_price_changed",
        "message": "The ticket price changed. Review the new total and confirm again.",
        "current_unit_price": "75.00",
    }
    assert available_seats(client, admin, event_id) == 2
    assert client.get("/api/bookings/me", headers=member).json() == []
    confirmed = client.post(
        f"{path}/book", json={"tickets": 2, "expected_unit_price": "75.00"}, headers=member
    )
    assert confirmed.status_code == 201
    assert confirmed.json()["total_price"] == "150.00"


def test_concurrent_retries_with_the_same_key_reserve_seats_once(client, member, admin, event):
    event_id = event[0]["id"]
    start = Barrier(2, timeout=5)
    headers = {**member, "Idempotency-Key": "test-booking-attempt"}

    def book():
        start.wait()
        return client.post(f"/api/events/{event_id}/book", json={"tickets": 1}, headers=headers)

    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [pool.submit(book), pool.submit(book)]
        first, retry = [task.result() for task in tasks]

    assert first.status_code == retry.status_code == 201
    assert first.json() == retry.json()
    assert available_seats(client, admin, event_id) == 1
    assert client.get("/api/bookings/me", headers=member).json() == [first.json()]

    conflict = client.post(f"/api/events/{event_id}/book", json={"tickets": 2}, headers=headers)
    assert conflict.status_code == 409
    assert "key" in conflict.json()["detail"].lower()
    assert available_seats(client, admin, event_id) == 1


def test_retry_resolves_existing_booking_even_after_event_removal(client, member, admin, event):
    event_id = event[0]["id"]
    path = f"/api/events/{event_id}"
    headers = {**member, "Idempotency-Key": "lost-booking-response"}
    payload = {"tickets": 2}
    original = client.post(f"{path}/book", json=payload, headers=headers)
    assert original.status_code == 201
    assert client.delete(path, headers=admin).status_code == 204

    retry = client.post(f"{path}/book", json=payload, headers=headers)
    assert retry.status_code == 201, retry.text
    assert retry.json()["id"] == original.json()["id"]
    assert retry.json()["event"]["deleted_at"] is not None
    assert client.get("/api/bookings/me", headers=member).json() == [retry.json()]


def test_booking_idempotency_header_is_allowed_from_configured_origins(settings):
    origin = "https://frontend.example.com"
    with TestClient(create_app(settings.model_copy(update={"cors_origins": [origin]}))) as client:
        response = client.options(
            "/api/events/1/book",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization, content-type, idempotency-key",
            },
        )
    assert response.status_code == 200
    assert "idempotency-key" in response.headers["access-control-allow-headers"].lower()


@pytest.mark.parametrize("offset_seconds", [0, 1])
def test_cannot_book_an_event_once_it_starts(client, member, admin, event, clock, offset_seconds):
    created = event[0]
    clock.now = datetime.fromisoformat(created["starts_at"]) + timedelta(seconds=offset_seconds)
    result = client.post(f"/api/events/{created['id']}/book", json={"tickets": 1}, headers=member)
    assert result.status_code == 409
    assert "started" in result.json()["detail"].lower()
    assert available_seats(client, admin, created["id"]) == 2
    assert client.get("/api/bookings/me", headers=member).json() == []


def test_overlapping_bookings_cannot_oversell_a_mysql_event(client, member, admin, account, event):
    event_id = event[0]["id"]
    second = account("second-buyer@example.com")
    start = Barrier(2, timeout=5)

    def book(headers):
        start.wait()
        return client.post(f"/api/events/{event_id}/book", json={"tickets": 2}, headers=headers)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first_response, second_response = list(pool.map(book, [member, second]))
    assert sorted([first_response.status_code, second_response.status_code]) == [201, 409]
    assert available_seats(client, admin, event_id) == 0
    assert sum(len(client.get("/api/bookings/me", headers=h).json()) for h in [member, second]) == 1


def test_only_admin_can_add_positive_whole_seats(client, member, admin, event):
    event_id = event[0]["id"]
    path = f"/api/events/{event_id}/add-seats"
    assert client.post(path, json={"seats": 50}, headers=member).status_code == 403
    for seats in [0, -1, 2.5, True, "2"]:
        assert client.post(path, json={"seats": seats}, headers=admin).status_code == 422
    assert available_seats(client, admin, event_id) == 2
    added = client.post(path, json={"seats": 50}, headers=admin)
    assert added.status_code == 200
    assert added.json()["seats_available"] == 52


def test_adding_seats_preserves_room_for_outstanding_tickets(client, member, admin, event):
    event_id = event[0]["id"]
    assert (
        client.post(f"/api/events/{event_id}/book", json={"tickets": 2}, headers=member).status_code
        == 201
    )
    response = client.post(
        f"/api/events/{event_id}/add-seats", json={"seats": 2_147_483_647}, headers=admin
    )
    assert response.status_code == 409
    assert available_seats(client, admin, event_id) == 0


def test_booking_endpoints_are_protected_and_missing_events_are_reported(client, member, event):
    event_id = event[0]["id"]
    assert client.post(f"/api/events/{event_id}/book", json={"tickets": 1}).status_code == 401
    assert client.get("/api/bookings/me").status_code == 401
    assert client.post("/api/events/0/book", json={"tickets": 1}, headers=member).status_code == 404


@pytest.fixture
def confirmed_booking(client, member, event):
    event_id = event[0]["id"]
    response = client.post(f"/api/events/{event_id}/book", json={"tickets": 2}, headers=member)
    assert response.status_code == 201
    return response.json()


def test_only_owner_can_cancel_and_inventory_is_restored_once(
    client, member, admin, confirmed_booking
):
    booking = confirmed_booking
    path = f"/api/bookings/{booking['id']}/cancel"
    assert client.post(path).status_code == 401
    assert client.post(path, headers=admin).status_code == 404
    assert available_seats(client, admin, booking["event_id"]) == 0

    cancelled = client.post(path, headers=member)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json() == {**booking, "status": "cancelled"}
    assert available_seats(client, admin, booking["event_id"]) == 2
    assert client.post(path, headers=member).status_code == 409
    assert available_seats(client, admin, booking["event_id"]) == 2


@pytest.mark.parametrize("offset_seconds", [0, 1])
def test_cannot_cancel_at_or_after_event_start(
    client, member, admin, clock, confirmed_booking, offset_seconds
):
    booking = confirmed_booking
    clock.now = datetime.fromisoformat(booking["event"]["starts_at"]) + timedelta(
        seconds=offset_seconds
    )
    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=member)
    assert response.status_code == 409
    assert available_seats(client, admin, booking["event_id"]) == 0
    assert client.get("/api/bookings/me", headers=member).json() == [booking]


def test_deleted_event_is_hidden_but_existing_booking_is_retained(
    client, member, admin, clock, confirmed_booking
):
    booking = confirmed_booking
    event_id = booking["event_id"]
    assert client.delete(f"/api/events/{event_id}", headers=admin).status_code == 204
    assert client.get("/api/events?include_past=true", headers=admin).json() == []
    assert (
        client.post(f"/api/events/{event_id}/book", json={"tickets": 1}, headers=member).status_code
        == 404
    )
    history = client.get("/api/bookings/me", headers=member).json()
    assert len(history) == 1
    assert history[0]["id"] == booking["id"]
    assert history[0]["status"] == "confirmed"
    assert datetime.fromisoformat(history[0]["event"]["deleted_at"]) == clock.now
    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel", headers=member)
    assert cancelled.status_code == 200
    assert cancelled.json()["event"]["deleted_at"] == history[0]["event"]["deleted_at"]


def test_concurrent_cancellations_return_seats_only_once(client, member, admin, confirmed_booking):
    booking = confirmed_booking
    start = Barrier(2, timeout=5)

    def cancel():
        start.wait()
        return client.post(f"/api/bookings/{booking['id']}/cancel", headers=member)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = [pool.submit(cancel), pool.submit(cancel)]
        assert sorted(task.result().status_code for task in responses) == [200, 409]
    assert available_seats(client, admin, booking["event_id"]) == 2
