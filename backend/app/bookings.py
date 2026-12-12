from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.auth import CurrentUser
from app.db import DBSession
from app.events import Price, WholeSeats, lock_event
from app.models import Booking, BookingStatus
from app.time import Clock

router = APIRouter(prefix="/api", tags=["Bookings"])
BookingKey = Annotated[
    str | None, Header(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")
]


class BookTickets(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tickets: WholeSeats
    expected_unit_price: Price | None = None


class BookedEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    venue: str
    category: str
    starts_at: datetime
    deleted_at: datetime | None


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    event_id: int
    tickets: int
    unit_price: Decimal
    total_price: Decimal
    booked_at: datetime
    status: BookingStatus
    event: BookedEvent


@router.post("/events/{event_id}/book", response_model=BookingRead, status_code=201)
def book_tickets(
    event_id: int,
    payload: BookTickets,
    db: DBSession,
    user: CurrentUser,
    clock: Clock,
    idempotency_key: BookingKey = None,
):
    event = lock_event(db, event_id, include_deleted=idempotency_key is not None)
    if idempotency_key is not None:
        # The event lock serializes retries. READ COMMITTED exposes the previous holder's booking.
        existing = db.scalar(
            select(Booking).where(
                Booking.event_id == event_id,
                Booking.user_id == user.id,
                Booking.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if existing.tickets != payload.tickets or payload.expected_unit_price not in (
                None,
                existing.unit_price,
            ):
                raise HTTPException(
                    409, "This booking key was already used for a different request."
                )
            return existing
        if event.deleted_at is not None:
            raise HTTPException(404, "Event not found.")

    now = clock()
    if event.starts_at <= now:
        raise HTTPException(409, "This event has already started.")
    if payload.tickets > event.seats_available:
        raise HTTPException(409, f"Only {event.seats_available} seats are available.")
    if (
        payload.expected_unit_price is not None
        and payload.expected_unit_price != event.ticket_price
    ):
        raise HTTPException(
            409,
            {
                "code": "ticket_price_changed",
                "message": "The ticket price changed. Review the new total and confirm again.",
                "current_unit_price": format(event.ticket_price, "f"),
            },
        )

    event.seats_available -= payload.tickets
    booking = Booking(
        user_id=user.id,
        event=event,
        tickets=payload.tickets,
        unit_price=event.ticket_price,
        total_price=event.ticket_price * payload.tickets,
        booked_at=now,
        status=BookingStatus.CONFIRMED,
        idempotency_key=idempotency_key,
    )
    db.add(booking)
    db.commit()
    return booking


@router.get("/bookings/me", response_model=list[BookingRead])
def list_bookings(db: DBSession, user: CurrentUser):
    query = (
        select(Booking)
        .options(joinedload(Booking.event))
        .where(Booking.user_id == user.id)
        .order_by(Booking.booked_at.desc(), Booking.id.desc())
    )
    return db.scalars(query).all()


@router.post("/bookings/{booking_id}/cancel", response_model=BookingRead)
def cancel_booking(booking_id: int, db: DBSession, user: CurrentUser, clock: Clock):
    event_id = db.scalar(
        select(Booking.event_id).where(Booking.id == booking_id, Booking.user_id == user.id)
    )
    if event_id is None:
        raise HTTPException(404, "Booking not found.")

    # Acquire the event lock first, then read the current booking state under a lock.
    event = lock_event(db, event_id, include_deleted=True)
    booking = db.get(Booking, booking_id, with_for_update=True)
    if booking is None:
        raise HTTPException(404, "Booking not found.")
    if booking.status == BookingStatus.CANCELLED:
        raise HTTPException(409, "This booking has already been cancelled.")
    if event.starts_at <= clock():
        raise HTTPException(409, "This event has already started.")

    booking.status = BookingStatus.CANCELLED
    event.seats_available += booking.tickets
    db.commit()
    return booking
