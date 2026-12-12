from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.time import UTCDateTime


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_admin: Mapped[bool] = mapped_column(default=False, server_default=false())


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("code", name="uq_events_code"),
        CheckConstraint("seats_available >= 0", name="ck_events_seats_nonnegative"),
        CheckConstraint("ticket_price >= 0", name="ck_events_price_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    venue: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(40))
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    seats_available: Mapped[int]
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
