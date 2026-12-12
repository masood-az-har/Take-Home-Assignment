from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.auth import CurrentUser
from app.db import DBSession
from app.events import WholeSeats, lock_active_event
from app.models import Booking, BookingStatus, Event
from app.time import Clock

router = APIRouter(prefix="/api", tags=["Bookings"])


class BookTickets(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tickets: WholeSeats


class BookedEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    venue: str
    category: str
    starts_at: datetime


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
    event_id: int, payload: BookTickets, db: DBSession, user: CurrentUser, clock: Clock
):
    event = lock_active_event(db, event_id)
    now = clock()
    if event.starts_at <= now:
        raise HTTPException(409, "This event has already started.")
    if payload.tickets > event.seats_available:
        raise HTTPException(409, f"Only {event.seats_available} seats are available.")

    event.seats_available -= payload.tickets
    booking = Booking(
        user_id=user.id,
        event=event,
        tickets=payload.tickets,
        unit_price=event.ticket_price,
        total_price=event.ticket_price * payload.tickets,
        booked_at=now,
        status=BookingStatus.CONFIRMED,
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
    event = db.get(Event, event_id, with_for_update=True)
    booking = db.get(Booking, booking_id, with_for_update=True)
    if event is None or booking is None:
        raise HTTPException(404, "Booking not found.")
    if booking.status == BookingStatus.CANCELLED:
        raise HTTPException(409, "This booking has already been cancelled.")
    if event.starts_at <= clock():
        raise HTTPException(409, "This event has already started.")

    booking.status = BookingStatus.CANCELLED
    event.seats_available += booking.tickets
    db.commit()
    return booking
