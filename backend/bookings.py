"""Booking conflict handling. Callers hold a SQLite write lock for the entire operation."""
from datetime import datetime, timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import delete, select

from .database import (Booking, BookingReview, BookingUpdate, GuestVisit, Room, RoomEvent,
                       Task, create_turnover, now)


class BookingEvent(BaseModel):
    event_id: str = Field(min_length=1, max_length=128, pattern=r"\S")
    type: Literal["checkout", "checkin"]
    room: int = Field(ge=100, le=999)
    occurred_at: AwareDatetime


def flag(db, hotel_id, number, reason, details):
    query = select(BookingReview).where(
        BookingReview.hotel_id == hotel_id, BookingReview.room_number == number,
        BookingReview.reason == reason, BookingReview.resolved_at.is_(None))
    existing = next((r for r in db.scalars(query) if r.details == details), None)
    if existing:
        return existing
    review = BookingReview(hotel_id=hotel_id, room_number=number, reason=reason, details=details)
    db.add(review)
    return review


def overlap(db, room_id, arrival, departure):
    return db.scalar(select(Booking).where(
        Booking.room_id == room_id, Booking.arrival < departure, Booking.departure > arrival))


def open_cleaning(db, room):
    return db.scalar(select(Task).where(Task.room_id == room.id, Task.turnover, Task.status == "pending"))


def set_room_status(db, room, status, when):
    """Apply a confirmed change without committing. Return the turnover and whether it was created."""
    task = open_cleaning(db, room)
    created = False
    if status == "dirty":
        if room.status == "occupied":
            db.execute(delete(GuestVisit).where(GuestVisit.room_id == room.id))
        if not task:
            task = create_turnover(db, room)
            created = True
    elif status == "ready":
        task.status, task.completed_at = "completed", when
    elif task:
        # An external check-in means the room has a guest. Never claim it was cleaned.
        task.status = "cancelled"
    room.status = status
    room.version += 1
    db.add(RoomEvent(hotel_id=room.hotel_id, room_id=room.id, status=status, created_at=when))
    return task, created


def apply_event(db, hotel_id, event):
    occurred = event.occurred_at.astimezone(timezone.utc)
    stamp = occurred.isoformat(timespec="microseconds")
    info = dict(event_id=event.event_id, type=event.type, occurred_at=stamp)
    prior = db.scalar(select(BookingUpdate).where(
        BookingUpdate.hotel_id == hotel_id, BookingUpdate.event_id == event.event_id))
    if prior:
        if (prior.room_number, prior.type, prior.occurred_at) == (event.room, event.type, stamp):
            return {"event_id": event.event_id, "outcome": "duplicate"}
        flag(db, hotel_id, event.room, "Event ID conflict", info)
        return {"event_id": event.event_id, "outcome": "review"}

    room = db.scalar(select(Room).where(Room.hotel_id == hotel_id, Room.room_number == event.room))
    reason, outcome = None, "applied"
    if room is None:
        reason, outcome = "Room no longer available.", "review"
    else:
        # A later manual checkout, clean or undo is also an ordering boundary.
        latest_change = db.scalar(select(RoomEvent.created_at).where(RoomEvent.room_id == room.id)
                                  .order_by(RoomEvent.created_at.desc()).limit(1))
        latest_update = db.scalar(select(BookingUpdate.occurred_at).where(
            BookingUpdate.hotel_id == hotel_id, BookingUpdate.room_number == event.room,
            BookingUpdate.outcome == "applied").order_by(BookingUpdate.occurred_at.desc()).limit(1))
        latest = max((datetime.fromisoformat(s) for s in (latest_change, latest_update) if s), default=None)
        if latest and occurred <= latest:
            reason, outcome = "Late booking update", "ignored"
        elif event.type == "checkin":
            if room.status == "occupied":
                reason, outcome = "Double check-in", "review"
            else:
                if room.status == "dirty":
                    reason = "Check-in before cleaning"
                set_room_status(db, room, "occupied", stamp)
        else:
            set_room_status(db, room, "dirty", stamp)
    if reason:
        flag(db, hotel_id, event.room, reason, info)
    db.add(BookingUpdate(hotel_id=hotel_id, room_number=event.room, outcome=outcome, **info))
    db.flush()
    return {"event_id": event.event_id, "outcome": outcome, "review": reason}

