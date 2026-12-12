"""Store bookings and track capacity independently of seats available."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import DATETIME

revision = "003_bookings"
down_revision = "002_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column("seat_capacity", sa.Integer(), nullable=True))
    op.execute("UPDATE events SET seat_capacity = seats_available")
    op.alter_column("events", "seat_capacity", existing_type=sa.Integer(), nullable=False)
    op.create_check_constraint(
        "ck_events_seats_within_capacity", "events", "seats_available <= seat_capacity"
    )

    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("tickets", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("total_price", sa.Numeric(20, 2), nullable=False),
        sa.Column("booked_at", DATETIME(fsp=6), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_bookings_user"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], name="fk_bookings_event"),
        sa.CheckConstraint("tickets > 0", name="ck_bookings_tickets_positive"),
        sa.CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_bookings_status"),
    )
    op.create_index("ix_bookings_user_id", "bookings", ["user_id"])
    op.create_index("ix_bookings_event_id", "bookings", ["event_id"])


def downgrade() -> None:
    op.drop_table("bookings")
    op.drop_constraint("ck_events_seats_within_capacity", "events", type_="check")
    op.drop_column("events", "seat_capacity")
