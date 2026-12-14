import hashlib
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import JSON, ForeignKey, Index, UniqueConstraint, create_engine, event, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
postgres_url = os.getenv("BUTLER_POSTGRES_URL")
if postgres_url:
    url = make_url(postgres_url)
    if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
        raise ValueError("BUTLER_POSTGRES_URL must point to PostgreSQL.")
    engine = create_engine(url.set(drivername="postgresql+psycopg"), pool_pre_ping=True,
                           pool_size=4, max_overflow=2, connect_args={"connect_timeout": 10})
else:
    DB_FILE = Path(os.getenv("BUTLER_DB_PATH", ROOT / "data" / "butler.sqlite3")).resolve()
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{DB_FILE.as_posix()}", connect_args={"check_same_thread": False, "timeout": 15})


def configure_sqlite(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA journal_mode=WAL")


if not postgres_url:
    event.listen(engine, "connect", configure_sqlite)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def lock(db: Session):
    if postgres_url:
        # Preserve SQLite's serialized write transactions, including overlap and deduplication checks.
        db.execute(text("SELECT pg_advisory_xact_lock(1901487347)"))
    else:
        db.execute(text("BEGIN IMMEDIATE"))


class Base(DeclarativeBase):
    pass


class Hotel(Base):
    __tablename__ = "hotels"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    demo: Mapped[bool] = mapped_column(default=False)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"))
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    phone: Mapped[str | None] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str]


class LoginSession(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[int]


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("hotel_id", "room_number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"))
    room_number: Mapped[int]
    floor: Mapped[int]
    status: Mapped[str]
    assigned_cleaner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(default=1)


class GuestRequest(Base):
    __tablename__ = "guest_requests"
    __table_args__ = (UniqueConstraint("hotel_id", "client_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"), index=True)
    client_id: Mapped[str]
    original_message: Mapped[str]
    room_number: Mapped[int | None]
    guest_name: Mapped[str | None]
    ai_processing_status: Mapped[str]
    reason: Mapped[str | None]
    created_at: Mapped[str] = mapped_column(default=now)


class GuestVisit(Base):
    __tablename__ = "guest_visits"
    digest: Mapped[str] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"))
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    name: Mapped[str]
    expires: Mapped[int]


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"))
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    arrival: Mapped[str]
    departure: Mapped[str]
    guest: Mapped[str | None]
    request_id: Mapped[str | None]


class BookingUpdate(Base):
    __tablename__ = "booking_updates"
    __table_args__ = (UniqueConstraint("hotel_id", "event_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"))
    event_id: Mapped[str]
    room_number: Mapped[int]
    type: Mapped[str]
    occurred_at: Mapped[str]
    outcome: Mapped[str]


class BookingReview(Base):
    __tablename__ = "booking_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"))
    room_number: Mapped[int]
    reason: Mapped[str]
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(default=now)
    resolved_at: Mapped[str | None]
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolution: Mapped[str | None]


class RoomEvent(Base):
    __tablename__ = "room_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"))
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    status: Mapped[str]
    created_at: Mapped[str] = mapped_column(default=now)


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id"), index=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    guest_request_id: Mapped[int | None] = mapped_column(ForeignKey("guest_requests.id"))
    type: Mapped[str]
    title: Mapped[str]
    description: Mapped[str]
    priority: Mapped[str] = mapped_column(default="normal")
    assigned_to: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")
    turnover: Mapped[bool] = mapped_column(default=False)
    translations: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(default=now)
    completed_at: Mapped[str | None]


Index("one_open_turnover", Task.room_id, unique=True,
      sqlite_where=Task.turnover & (Task.status == "pending"),
      postgresql_where=Task.turnover & (Task.status == "pending"))


class Change(Base):
    __tablename__ = "room_changes"
    token: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    previous: Mapped[str]
    version: Mapped[int]
    task_id: Mapped[int]
    created_task: Mapped[bool]
    expires: Mapped[int]


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1)
    return salt + ":" + digest.hex()


def create_turnover(db, room):
    cleaner = db.get(User, room.assigned_cleaner_id) if room.assigned_cleaner_id else None
    task = Task(hotel_id=room.hotel_id, room_id=room.id, type="cleaning", title="Clean room",
                description="Prepare the room for the next guest.", assigned_to=cleaner.name if cleaner else "Housekeeping",
                turnover=True)
    db.add(task)
    db.flush()
    return task


def upgrade_local_sqlite(db):
    # Keep existing messages and sessions when upgrading a local hotel.
    columns = {column["name"] for column in db.execute(text("PRAGMA table_info(guest_requests)")).mappings()}
    if "room_number" not in columns:
        db.execute(text("ALTER TABLE guest_requests ADD COLUMN room_number INTEGER"))
    if "guest_name" not in columns:
        db.execute(text("ALTER TABLE guest_requests ADD COLUMN guest_name TEXT"))
    booking_fields = {row[1] for row in db.execute(text("PRAGMA table_info(bookings)"))}
    if "guest" not in booking_fields:
        db.execute(text("ALTER TABLE bookings ADD COLUMN guest TEXT"))
    if "request_id" not in booking_fields:
        db.execute(text("ALTER TABLE bookings ADD COLUMN request_id TEXT"))


def initialize():
    with Session(engine) as db:
        lock(db)
        Base.metadata.create_all(db.connection())
        if not postgres_url:
            upgrade_local_sqlite(db)
        if db.scalar(select(Hotel.id).where(Hotel.demo)):
            db.commit()
            return
        hotel = Hotel(name="The Marigold Hotel", demo=True)
        db.add(hotel)
        db.flush()
        staff = []
        for name, email, role in [
            ("Maya Patel", "maya", "manager"), ("Asha Roy", "asha", "cleaner"),
            ("Ravi Shah", "ravi", "cleaner"), ("Nora Lee", "nora", "maintenance"),
        ]:
            password = os.getenv("BUTLER_DEMO_PASSWORD", "MarigoldDemo24!") if role == "manager" else secrets.token_urlsafe(32)
            user = User(hotel_id=hotel.id, name=name, email=email+"@marigold.example", role=role, password_hash=hash_password(password))
            db.add(user)
            staff.append(user)
        db.flush()
        rooms = {}
        for index, (number, status) in enumerate([
            (101, "ready"), (102, "dirty"), (103, "occupied"), (104, "ready"),
            (105, "dirty"), (106, "occupied"), (201, "dirty"), (202, "occupied"),
            (301, "ready"), (302, "occupied"),
        ]):
            room = Room(hotel_id=hotel.id, room_number=number, floor=number//100, status=status,
                        assigned_cleaner_id=staff[1+index%2].id)
            db.add(room)
            db.flush()
            rooms[number] = room
            if status == "dirty":
                create_turnover(db, room)
        for number, kind, title, description, priority, assignee in [
            (103, "request", "Extra pillows", "Bring an extra pillow.", "normal", staff[1].name),
            (106, "request", "Water refill", "Deliver drinking water.", "low", staff[2].name),
            (101, "complaint", "AC making noise", "Inspect the air conditioner.", "high", "Maintenance"),
            (102, "request", "Extra towels", "Bring two fresh bath towels.", "normal", staff[2].name),
        ]:
            db.add(Task(hotel_id=hotel.id, room_id=rooms[number].id, type=kind, title=title,
                        description=description, priority=priority, assigned_to=assignee))
        db.commit()


def session():
    with Session(engine, expire_on_commit=False) as db:
        yield db
