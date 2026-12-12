from decimal import Decimal
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import AdminUser, CurrentUser
from app.db import DBSession
from app.models import Event
from app.time import Clock

router = APIRouter(prefix="/api/events", tags=["Events"])
MAX_SEATS = 2_147_483_647

Price = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2, allow_inf_nan=False)]
WholeSeats = Annotated[int, Field(strict=True, gt=0, le=MAX_SEATS)]
EventCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$"),
]
EventName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Venue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class EventDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: EventCode
    name: EventName
    venue: Venue
    category: Category
    starts_at: AwareDatetime
    ticket_price: Price

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.upper()


class EventCreate(EventDetails):
    seats_available: Annotated[int, Field(strict=True, ge=0, le=MAX_SEATS)]


class EventRead(EventCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class AddSeats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seats: WholeSeats


class EventFilters(BaseModel):
    name: EventName | None = None
    venue: Venue | None = None
    category: Category | None = None
    date_from: AwareDatetime | None = None
    date_to: AwareDatetime | None = None
    price_min: Price | None = None
    price_max: Price | None = None

    @model_validator(mode="after")
    def validate_ranges(self) -> Self:
        if (
            self.date_from is not None
            and self.date_to is not None
            and self.date_from > self.date_to
        ):
            raise ValueError("The start of the date range must be before or equal to the end.")
        if self.price_min is not None and self.price_max is not None:
            if self.price_min > self.price_max:
                raise ValueError("The minimum price must be lower than or equal to the maximum.")
        return self


def active_events():
    return select(Event).where(Event.deleted_at.is_(None)).order_by(Event.starts_at, Event.id)


def lock_active_event(db: Session, event_id: int) -> Event:
    event = db.scalar(
        select(Event).where(Event.id == event_id, Event.deleted_at.is_(None)).with_for_update()
    )
    if event is None:
        raise HTTPException(404, "Event not found.")
    return event


def save_event(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.args[0] != 1062:
            raise
        raise HTTPException(409, "An event with this event code already exists.") from exc


@router.get("", response_model=list[EventRead])
def list_events(db: DBSession, user: CurrentUser, clock: Clock, include_past: bool = False):
    query = active_events()
    if include_past and not user.is_admin:
        raise HTTPException(403, "Administrator access is required.")
    if not include_past:
        query = query.where(Event.starts_at > clock())
    return db.scalars(query).all()


@router.get("/search", response_model=list[EventRead])
def search_events(
    db: DBSession, _user: CurrentUser, clock: Clock, filters: Annotated[EventFilters, Query()]
):
    query = active_events().where(Event.starts_at > clock())
    if filters.name is not None:
        query = query.where(Event.name.icontains(filters.name, autoescape=True))
    if filters.venue is not None:
        query = query.where(Event.venue.icontains(filters.venue, autoescape=True))
    if filters.category is not None:
        query = query.where(func.lower(Event.category) == filters.category.lower())
    if filters.date_from is not None:
        query = query.where(Event.starts_at >= filters.date_from)
    if filters.date_to is not None:
        query = query.where(Event.starts_at <= filters.date_to)
    if filters.price_min is not None:
        query = query.where(Event.ticket_price >= filters.price_min)
    if filters.price_max is not None:
        query = query.where(Event.ticket_price <= filters.price_max)
    return db.scalars(query).all()


@router.post("", response_model=EventRead, status_code=201)
def create_event(payload: EventCreate, db: DBSession, _admin: AdminUser):
    event = Event(**payload.model_dump(), seat_capacity=payload.seats_available)
    db.add(event)
    save_event(db)
    db.refresh(event)
    return event


@router.put("/{event_id}", response_model=EventRead)
def update_event(event_id: int, payload: EventDetails, db: DBSession, _admin: AdminUser):
    event = lock_active_event(db, event_id)
    for field, value in payload.model_dump().items():
        setattr(event, field, value)
    save_event(db)
    db.refresh(event)
    return event


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int, db: DBSession, _admin: AdminUser, clock: Clock):
    event = lock_active_event(db, event_id)
    event.deleted_at = clock()
    db.commit()
    return Response(status_code=204)


@router.post("/{event_id}/add-seats", response_model=EventRead)
def add_seats(event_id: int, payload: AddSeats, db: DBSession, _admin: AdminUser):
    event = lock_active_event(db, event_id)
    if event.seat_capacity + payload.seats > MAX_SEATS:
        raise HTTPException(409, "The additional seats exceed the maximum event capacity.")
    event.seat_capacity += payload.seats
    event.seats_available += payload.seats
    db.commit()
    return event
