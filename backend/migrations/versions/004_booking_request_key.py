"""Allow clients to retry ticket purchases without creating another booking."""

import sqlalchemy as sa
from alembic import op

revision = "004_booking_request_key"
down_revision = "003_bookings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "bookings",
        sa.Column("idempotency_key", sa.String(128, collation="utf8mb4_bin"), nullable=True),
    )
    op.create_unique_constraint(
        "uq_bookings_request", "bookings", ["event_id", "user_id", "idempotency_key"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_bookings_request", "bookings", type_="unique")
    op.drop_column("bookings", "idempotency_key")
