"""Create event inventory and enforce unique event codes."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import DATETIME

revision = "002_events"
down_revision = "001_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("venue", sa.String(160), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("starts_at", DATETIME(fsp=6), nullable=False),
        sa.Column("ticket_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("seats_available", sa.Integer(), nullable=False),
        sa.Column("deleted_at", DATETIME(fsp=6), nullable=True),
        sa.UniqueConstraint("code", name="uq_events_code"),
        sa.CheckConstraint("seats_available >= 0", name="ck_events_seats_nonnegative"),
        sa.CheckConstraint("ticket_price >= 0", name="ck_events_price_nonnegative"),
    )
    op.create_index("ix_events_starts_at", "events", ["starts_at"])


def downgrade() -> None:
    op.drop_table("events")
