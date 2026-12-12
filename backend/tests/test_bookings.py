from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

import pytest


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
    client, member, admin, confirmed_booking
):
    booking = confirmed_booking
    event_id = booking["event_id"]
    assert client.delete(f"/api/events/{event_id}", headers=admin).status_code == 204
    assert client.get("/api/events?include_past=true", headers=admin).json() == []
    assert (
        client.post(f"/api/events/{event_id}/book", json={"tickets": 1}, headers=member).status_code
        == 404
    )
    assert client.get("/api/bookings/me", headers=member).json() == [booking]
    assert client.post(f"/api/bookings/{booking['id']}/cancel", headers=member).status_code == 200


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
