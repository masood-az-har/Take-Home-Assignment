import argparse
import os
from datetime import timedelta
from decimal import Decimal
from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.auth import passwords
from app.config import Settings
from app.models import Event, User
from app.time import utc_now

DEMO_EVENTS = [
    ("DEMO-STUDIO", "Studio Sessions", "Studio Annex, Indiranagar", "Concert", 6, "650.00", 28),
    ("DEMO-DESIGN", "Design Forum", "Cobalt Hall, Whitefield", "Conference", 9, "1200.00", 64),
    ("DEMO-AFTER", "After the Interval", "Black Box Studio, JP Nagar", "Theatre", 12, "500.00", 15),
    ("DEMO-COURT", "Evening Court League", "Foundry Court, Koramangala", "Sports", 15, "350.00", 0),
    ("DEMO-ACOUSTIC", "Acoustic Sunday", "Courtyard Stage, Jayanagar", "Concert", 20, "450.00", 22),
    (
        "DEMO-LIGHT",
        "The Hour Between",
        "Lantern Theatre, Malleshwaram",
        "Theatre",
        27,
        "550.00",
        36,
    ),
]


def add_demo_events(db: Session) -> int:
    known_codes = set(db.scalars(select(Event.code).where(Event.code.startswith("DEMO-"))))
    today = utc_now().replace(hour=13, minute=30, second=0, microsecond=0)
    count = 0

    for code, name, venue, category, days, price, seats in DEMO_EVENTS:
        if code in known_codes:
            continue
        db.add(
            Event(
                code=code,
                name=name,
                venue=venue,
                category=category,
                starts_at=today + timedelta(days=days),
                ticket_price=Decimal(price),
                seats_available=seats,
                seat_capacity=seats,
            )
        )
        count += 1
    return count


def add_admin(db: Session, email: str) -> bool:
    try:
        email = TypeAdapter(EmailStr).validate_python(email).lower()
    except ValidationError as exc:
        raise ValueError("Provide a valid administrator email address.") from exc

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.is_admin:
            return False
        raise ValueError("That email already belongs to a customer. Use a different email.")

    password = os.getenv("DOORLIGHT_ADMIN_PASSWORD")
    if password is None:
        password = getpass("Administrator password: ")
        if getpass("Repeat password: ") != password:
            raise ValueError("The passwords do not match.")
    if not 8 <= len(password) <= 128:
        raise ValueError("Use a password with 8 to 128 characters.")

    db.add(User(email=email, password_hash=passwords.hash(password), is_admin=True))
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Add an administrator or seed demo events.")
    parser.add_argument("--demo", action="store_true", help="Add example events for local use.")
    parser.add_argument("--admin-email", help="Create an administrator with this email.")
    args = parser.parse_args()
    if not (args.admin_email or args.demo):
        parser.error("Choose --demo, --admin-email, or both.")

    engine = create_engine(Settings().database_url)
    messages = []
    try:
        with Session(engine) as db:
            if args.admin_email:
                created = add_admin(db, args.admin_email)
                messages.append(
                    "Administrator created." if created else "Administrator already exists."
                )
            if args.demo:
                messages.append(f"Added {add_demo_events(db)} demo events.")
            db.commit()
    except ValueError as exc:
        parser.error(str(exc))
    finally:
        engine.dispose()
    for message in messages:
        print(message)


if __name__ == "__main__":
    main()
