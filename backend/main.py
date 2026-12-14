import hashlib
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import BackgroundTasks, Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import intake
from .bookings import BookingEvent, apply_event, flag, open_cleaning, overlap, set_room_status
from .database import BookingReview
from .database import (ROOT, Booking, Change, GuestRequest, GuestVisit, Hotel, LoginSession, Room, RoomEvent, Task, User, engine,
                       hash_password, initialize, lock, now, session)


@asynccontextmanager
async def lifespan(_):
    initialize()
    yield


app = FastAPI(title="Butler housekeeping", version="1.0", lifespan=lifespan)
DB = Depends(session)


@app.middleware("http")
async def protect_writes(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get("x-butler") != "1":
        return JSONResponse({"detail": "Access denied."}, status_code=403)
    result = await call_next(request)
    if request.url.path.startswith("/api/"):
        result.headers["Cache-Control"] = "no-store"
    return result


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(butler_session: str | None = Cookie(None), db: Session = DB):
    record = db.get(LoginSession, digest(butler_session or ""))
    if not record or record.expires < time.time():
        raise HTTPException(401, "Sign in again to continue.")
    return db.get(User, record.user_id)


AUTH = Depends(current_user)


def authenticate(response, db, user):
    token = secrets.token_urlsafe(40)
    db.execute(delete(LoginSession).where(LoginSession.expires < time.time()))
    db.add(LoginSession(digest=digest(token), user_id=user.id, expires=int(time.time())+43200))
    db.commit()
    response.set_cookie("butler_session", token, max_age=43200, httponly=True, samesite="strict",
                        secure=os.getenv("BUTLER_SECURE_COOKIE") == "1", path="/")
    return {"id": user.id}


class Login(BaseModel):
    identifier: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=256)


@app.post("/api/auth/demo")
def demo(response: Response, db: Session = DB):
    user = db.scalar(select(User).join(Hotel).where(Hotel.demo, User.email == "maya@marigold.example"))
    return authenticate(response, db, user)


@app.post("/api/auth/login")
def login(body: Login, response: Response, db: Session = DB):
    value = body.identifier.strip().lower()
    user = db.scalar(select(User).where(or_(User.email == value, User.phone == value)))
    if not user or not secrets.compare_digest(hash_password(body.password, user.password_hash.split(":")[0]), user.password_hash):
        raise HTTPException(401, "Invalid email, phone number, or password.")
    return authenticate(response, db, user)


@app.post("/api/auth/logout")
def logout(response: Response, butler_session: str | None = Cookie(None), db: Session = DB):
    db.execute(delete(LoginSession).where(LoginSession.digest == digest(butler_session or "")))
    db.commit()
    response.delete_cookie("butler_session", path="/")
    return {"ok": True}


def manager(user):
    if user.role != "manager":
        raise HTTPException(403, "Access denied.")


def scoped(db, cls, ident, user):
    record = db.get(cls, ident)
    if record is None or record.hotel_id != user.hotel_id:
        raise HTTPException(404, "Room no longer available." if cls == Room else "Check the details and try again.")
    return record


def rows(db, cls, user):
    return list(db.scalars(select(cls).where(cls.hotel_id == user.hotel_id).order_by(cls.id)))


def serialize(row, fields):
    return {k: getattr(row, k) for k in fields.split()}


def room_data(room):
    return serialize(room, "id room_number floor status assigned_cleaner_id version")


def task_data(task):
    return serialize(task, "id room_id guest_request_id type title description translations priority assigned_to status turnover created_at completed_at")


def staff_data(user):
    return serialize(user, "id name role")


def message_data(message):
    return serialize(message, "id room_number guest_name original_message ai_processing_status reason created_at")


@app.get("/api/health")
def health(db: Session = DB):
    db.scalar(select(1))
    return {"status": "ok"}


def recover_intake(db, hotel_id):
    # A process that stops between saving a message and receiving a model response leaves a recoverable inbox item.
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import update
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=8)).isoformat()
    db.execute(update(GuestRequest).where(GuestRequest.hotel_id == hotel_id, GuestRequest.ai_processing_status == "processing",
                                          GuestRequest.created_at < cutoff).values(ai_processing_status="review", reason="Manual review"))
    db.commit()


@app.get("/api/workspace")
def workspace(user: User = AUTH, db: Session = DB):
    recover_intake(db, user.hotel_id)
    hotel = db.get(Hotel, user.hotel_id)
    return {"user": staff_data(user), "hotel": serialize(hotel, "id name demo"), "staff": [staff_data(s) for s in rows(db, User, user)],
            "rooms": [room_data(r) for r in rows(db, Room, user)], "tasks": [task_data(t) for t in reversed(rows(db, Task, user))],
            "messages": [message_data(m) for m in reversed(rows(db, GuestRequest, user))],
            "events": [serialize(e, "room_id status created_at") for e in rows(db, RoomEvent, user)],
            "bookings": [serialize(b, "id room_id arrival departure guest") for b in rows(db, Booking, user)],
            "booking_reviews": [serialize(r, "id room_number reason details created_at")
                                for r in reversed(rows(db, BookingReview, user)) if not r.resolved_at],
            "today": hotel_today().isoformat()}


@app.get("/api/rooms")
def rooms(user: User = AUTH, db: Session = DB):
    return [room_data(r) for r in rows(db, Room, user)]


@app.get("/api/rooms/{ident}")
def detail(ident: int, user: User = AUTH, db: Session = DB):
    room = scoped(db, Room, ident, user)
    return {**room_data(room), "tasks": [task_data(t) for t in db.scalars(select(Task).where(Task.room_id == ident))]}


class Version(BaseModel):
    version: int = Field(ge=1)


class Assignment(Version):
    cleaner_id: int | None


def check_version(room, version):
    if room.version != version:
        raise HTTPException(409, "This room has changed. Refresh and try again.")


@app.post("/api/rooms/{ident}/assign")
def assign(ident: int, body: Assignment, user: User = AUTH, db: Session = DB):
    lock(db)
    room = scoped(db, Room, ident, user)
    check_version(room, body.version)
    cleaner = scoped(db, User, body.cleaner_id, user) if body.cleaner_id else None
    if cleaner and cleaner.role != "cleaner":
        raise HTTPException(422, "Check the details and try again.")
    room.assigned_cleaner_id = body.cleaner_id
    room.version += 1
    current = open_cleaning(db, room)
    if current:
        current.assigned_to = cleaner.name if cleaner else "Housekeeping"
    db.commit()
    return room_data(room)


def transition(db, room, action, version, user):
    if action == "checkin":
        manager(user)
    if action in {"checkin", "checkout"} and (room.version != version or
            (action == "checkin" and room.status != "ready")):
        reason = "Late booking update"
        if action == "checkin":
            reason = "Double check-in" if room.status == "occupied" else "Check-in blocked"
        flag(db, user.hotel_id, room.room_number, reason, {"type": action, "version": version})
        db.commit()
        raise HTTPException(409, "Booking sent for review")
    check_version(room, version)
    required = {"checkout": "occupied", "tidy": "ready", "clean": "dirty", "checkin": "ready"}
    if room.status != required[action] or (action == "clean" and not open_cleaning(db, room)):
        raise HTTPException(409, "This room has changed. Refresh and try again.")
    old = room.status
    target = {"checkout":"dirty", "tidy":"dirty", "checkin":"occupied", "clean":"ready"}[action]
    task, created_task = set_room_status(db, room, target, now())
    change = Change(token=secrets.token_urlsafe(24), user_id=user.id, room_id=room.id, previous=old,
                    version=room.version, task_id=task.id if task else 0, created_task=created_task, expires=int(time.time())+60)
    db.execute(delete(Change).where(Change.expires < time.time()))
    db.add(change)
    db.commit()
    return {"room": room_data(room), "undo": change.token}


@app.post("/api/rooms/{ident}/status/{action}")
def change_room(ident: int, action: Literal["checkout", "clean", "tidy", "checkin"], body: Version, user: User = AUTH, db: Session = DB):
    lock(db)
    return transition(db, scoped(db, Room, ident, user), action, body.version, user)


@app.post("/api/undo/{token}")
def undo(token: str, user: User = AUTH, db: Session = DB):
    lock(db)
    record = db.get(Change, token)
    if not record or record.user_id != user.id or record.expires < time.time():
        raise HTTPException(409, "This room has changed. Refresh and try again.")
    room = scoped(db, Room, record.room_id, user)
    check_version(room, record.version)
    task = scoped(db, Task, record.task_id, user) if record.task_id else None
    if record.created_task:
        db.delete(task)
    elif record.previous == "dirty":
        task.status, task.completed_at = "pending", None
    room.status = record.previous
    db.add(RoomEvent(hotel_id=user.hotel_id, room_id=room.id, status=room.status))
    room.version += 1
    db.delete(record)
    db.commit()
    return room_data(room)


class StaffInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=254)
    phone: str | None = Field(default=None, pattern=r"^\+?[\d -]{6,20}$")
    password: str = Field(min_length=10, max_length=256)
    role: Literal["cleaner", "maintenance", "staff", "manager"]


@app.post("/api/staff", status_code=201)
def new_staff(body: StaffInput, user: User = AUTH, db: Session = DB):
    manager(user)
    member = User(hotel_id=user.hotel_id, name=body.name.strip(), email=body.email.strip().lower(), phone=body.phone,
                  password_hash=hash_password(body.password), role=body.role)
    if not member.name:
        raise HTTPException(422, "Check the details and try again.")
    db.add(member)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Check the details and try again.")
    return staff_data(member)


class TaskInput(BaseModel):
    room_id: int
    type: intake.Kind
    title: str = Field(min_length=1, max_length=140)
    description: str = Field(min_length=1, max_length=1000)
    priority: intake.Priority
    assigned_to: str = Field(min_length=1, max_length=80)
    language: intake.Lang = "en"

    @field_validator("title", "description")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Empty text")
        return value.strip()


def insert_task(db, user, item, source=None):
    scoped(db, Room, item.room_id, user)
    allowed = {"Housekeeping", "Maintenance", "Front desk", *(s.name for s in rows(db, User, user))}
    if item.assigned_to not in allowed:
        raise HTTPException(422, "Check the details and try again.")
    task = Task(hotel_id=user.hotel_id, guest_request_id=source, **item.model_dump(exclude={"language"}),
                translations={item.language: {"title": item.title, "description": item.description}})
    db.add(task)
    return task


@app.post("/api/tasks", status_code=201)
def new_task(body: TaskInput, user: User = AUTH, db: Session = DB):
    task = insert_task(db, user, body)
    db.commit()
    return task_data(task)


@app.get("/api/tasks")
def tasks(user: User = AUTH, db: Session = DB):
    return [task_data(t) for t in reversed(rows(db, Task, user))]


@app.get("/api/requests")
def requests(user: User = AUTH, db: Session = DB):
    return [t for t in tasks(user, db) if t["type"] == "request"]


@app.get("/api/complaints")
def complaints(user: User = AUTH, db: Session = DB):
    return [t for t in tasks(user, db) if t["type"] == "complaint"]


@app.post("/api/tasks/{ident}/complete")
def complete(ident: int, user: User = AUTH, db: Session = DB):
    lock(db)
    task = scoped(db, Task, ident, user)
    if task.status == "cancelled":
        raise HTTPException(409, "This room has changed. Refresh and try again.")
    if task.status == "completed":
        return {"ok": True}
    if task.turnover:
        room = scoped(db, Room, task.room_id, user)
        return transition(db, room, "clean", room.version, user)
    task.status, task.completed_at = "completed", now()
    db.commit()
    return {"ok": True}


class MessageInput(BaseModel):
    text: str = Field(min_length=1, max_length=2400)
    room_number: int | None = Field(default=None, ge=100, le=999)
    language: intake.Lang
    client_id: str = Field(min_length=8, max_length=80)


@app.post("/api/messages")
def submit(body: MessageInput, background: BackgroundTasks, defer: bool = False,
           user: User = AUTH, db: Session = DB):
    lock(db)
    match = db.scalar(select(GuestRequest).where(GuestRequest.hotel_id == user.hotel_id, GuestRequest.client_id == body.client_id))
    if match:
        if match.original_message != body.text or match.room_number != body.room_number:
            raise HTTPException(409, "Check the details and try again.")
        return message_data(match)
    saved = GuestRequest(hotel_id=user.hotel_id, client_id=body.client_id, original_message=body.text,
                         room_number=body.room_number, ai_processing_status="processing")
    db.add(saved)
    db.commit()
    if defer:
        background.add_task(run_inference, saved.id, body.language)
        return message_data(saved)
    return process_saved(db, saved, user, body)


def process_saved(db, saved, user, body):
    ident = saved.id
    room_map = {r.room_number: r.id for r in rows(db, Room, user)}
    try:
        result = intake.classify(body.text, body.language, room_map, body.room_number, hotel_id=user.hotel_id)
        lock(db)
        db.refresh(saved)
        if saved.ai_processing_status != "processing":
            return message_data(saved)
        for item in result:
            task = insert_task(db, user, TaskInput(room_id=room_map[item.room_number], type=item.type, title=item.title,
                        description=item.description, priority=item.priority, assigned_to=item.team, language=body.language), ident)
            if item._copies:
                task.translations = item._copies
        saved.ai_processing_status = "processed"
        db.commit()
    except Exception as exc:
        intake.log_failure(exc)
        db.rollback()
        lock(db)
        saved = db.get(GuestRequest, ident)
        if saved.ai_processing_status == "processing":
            saved.ai_processing_status = "review"
            saved.reason = "A room number and a clear message are needed." if isinstance(exc, ValueError) else "Review required"
        db.commit()
    return message_data(saved)


@app.get("/api/reviews")
def reviews(user: User = AUTH, db: Session = DB):
    recover_intake(db, user.hotel_id)
    return [message_data(m) for m in rows(db, GuestRequest, user) if m.ai_processing_status == "review"]


class Review(BaseModel):
    items: list[TaskInput] = Field(min_length=1, max_length=16)


@app.post("/api/reviews/{ident}")
def review(ident: int, body: Review, user: User = AUTH, db: Session = DB):
    lock(db)
    message = scoped(db, GuestRequest, ident, user)
    if message.ai_processing_status != "review":
        raise HTTPException(409, "Check the details and try again.")
    for item in body.items:
        insert_task(db, user, item, ident)
    message.ai_processing_status, message.reason = "reviewed", None
    db.commit()
    return message_data(message)


@app.post("/api/tasks/{ident}/translate/{lang}")
def translate_task(ident: int, lang: intake.Lang, user: User = AUTH, db: Session = DB):
    task = scoped(db, Task, ident, user)
    cached = (task.translations or {}).get(lang)
    if cached:
        return cached
    try:
        translated = intake.translate(task.title, task.description, lang).model_dump()
    except Exception as exc:
        intake.log_failure(exc)
        raise HTTPException(503, "Something went wrong. Please try again.")
    lock(db)
    db.refresh(task)
    task.translations = {**(task.translations or {}), lang: translated}
    db.commit()
    return translated


# Guest visits are write-only, scoped to a single room in the exercise hotel.
class GuestStart(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    room_number: int


@app.post("/api/guest/start")
def guest_start(body: GuestStart, db: Session = DB):
    lock(db)
    room = db.scalar(select(Room).join(Hotel).where(Hotel.demo, Room.room_number == body.room_number))
    if not room or not body.name.strip():
        raise HTTPException(422, "Check the details and try again.")
    token = secrets.token_urlsafe(32)
    db.execute(delete(GuestVisit).where(GuestVisit.expires <= time.time()))
    db.add(GuestVisit(digest=digest(token), hotel_id=room.hotel_id, room_id=room.id,
                      name=body.name.strip(), expires=int(time.time()) + 43200))
    db.commit()
    return {"token": token}


class GuestPost(BaseModel):
    token: str = Field(min_length=20, max_length=100)
    client_id: str = Field(min_length=8, max_length=80)
    quick: Literal["towels", "water", "pillows"] | None = None
    text: str = Field(default="", max_length=2400)


QUICK = {"towels": "Extra towels", "water": "Water bottles", "pillows": "Extra pillows"}


def run_inference(ident, language="en"):
    with Session(engine) as db:
        message = db.get(GuestRequest, ident)
        if not message or message.ai_processing_status != "processing":
            return
        body = MessageInput(text=message.original_message, language=language, room_number=message.room_number,
                            client_id=message.client_id)
        process_saved(db, message, message, body)


@app.post("/api/guest/messages", status_code=202)
def guest_message(body: GuestPost, background: BackgroundTasks, db: Session = DB):
    lock(db)
    visit = db.get(GuestVisit, digest(body.token))
    if not visit or visit.expires <= time.time():
        raise HTTPException(401, "Sign in again to continue.")
    room = scoped(db, Room, visit.room_id, visit)
    if bool(body.quick) == bool(body.text.strip()):
        raise HTTPException(422, "Check the details and try again.")
    original = QUICK[body.quick] if body.quick else body.text
    key = "guest:" + digest(visit.digest + ":" + body.client_id)
    previous = db.scalar(select(GuestRequest).where(GuestRequest.hotel_id == visit.hotel_id,
                                                    GuestRequest.client_id == key))
    if previous:
        if previous.original_message != original:
            raise HTTPException(409, "Check the details and try again.")
        return {"received": True}
    saved = GuestRequest(hotel_id=visit.hotel_id, guest_name=visit.name, room_number=room.room_number,
                         client_id=key, original_message=original,
                         ai_processing_status="processed" if body.quick else "processing")
    db.add(saved)
    db.flush()
    if body.quick:
        db.add(Task(hotel_id=room.hotel_id, room_id=room.id, guest_request_id=saved.id, type="request",
                    title=original, description="Guest request", assigned_to="Housekeeping"))
    else:
        background.add_task(run_inference, saved.id)
    db.commit()
    return {"received": True}


class Stay(BaseModel):
    room_id: int
    arrival: date
    departure: date
    guest: str = Field(default="", max_length=60)
    request_id: str | None = Field(default=None, min_length=8, max_length=80)


def hotel_today():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


@app.post("/api/bookings", status_code=201)
def reserve(body: Stay, user: User = AUTH, db: Session = DB):
    manager(user)
    lock(db)
    room = scoped(db, Room, body.room_id, user)
    if body.arrival < hotel_today() or body.departure <= body.arrival:
        raise HTTPException(422, "Check the details and try again.")
    arrival, departure = body.arrival.isoformat(), body.departure.isoformat()
    guest = body.guest.strip() or None
    details = dict(arrival=arrival, departure=departure, guest=guest)
    if body.request_id:
        match = db.scalar(select(Booking).where(Booking.hotel_id == user.hotel_id,
                                                Booking.request_id == body.request_id))
        if match:
            if (match.room_id, match.arrival, match.departure, match.guest) == (room.id, arrival, departure, guest):
                return {"ok": True, "duplicate": True}
            flag(db, user.hotel_id, room.room_number, "Event ID conflict", details)
            db.commit()
            raise HTTPException(409, "Booking sent for review")
    conflict = overlap(db, room.id, arrival, departure)
    if conflict:
        details.update(existing_guest=conflict.guest, existing_arrival=conflict.arrival,
                       existing_departure=conflict.departure)
        flag(db, user.hotel_id, room.room_number, "Already booked", details)
        db.commit()
        raise HTTPException(409, "Booking sent for review")
    db.add(Booking(hotel_id=user.hotel_id, room_id=room.id, request_id=body.request_id, **details))
    db.commit()
    return {"ok": True}


@app.post("/api/bookings/{ident}/cancel")
def cancel_stay(ident: int, user: User = AUTH, db: Session = DB):
    manager(user)
    lock(db)
    stay = scoped(db, Booking, ident, user)
    if stay.arrival < hotel_today().isoformat():
        raise HTTPException(409, "Check the details and try again.")
    db.delete(stay)
    db.commit()
    return {"ok": True}



@app.post("/api/booking-events")
def booking_events(body: BookingEvent | list[BookingEvent], user: User = AUTH, db: Session = DB):
    manager(user)
    lock(db)
    inputs = body if isinstance(body, list) else [body]
    if not 1 <= len(inputs) <= 100:
        raise HTTPException(422, "Check the details and try again.")
    outcomes = [apply_event(db, user.hotel_id, event) for event in inputs]
    db.commit()
    return outcomes if isinstance(body, list) else outcomes[0]


class Resolution(BaseModel):
    room_id: int | None = None


@app.post("/api/booking-reviews/{ident}/resolve")
def resolve_booking(ident: int, body: Resolution, user: User = AUTH, db: Session = DB):
    manager(user)
    lock(db)
    issue = scoped(db, BookingReview, ident, user)
    if issue.resolved_at:
        raise HTTPException(409, "Check the details and try again.")
    issue.resolution = "Keep current record"
    if body.room_id is not None:
        room = scoped(db, Room, body.room_id, user)
        details = issue.details
        if issue.reason != "Already booked" or details["arrival"] < hotel_today().isoformat():
            raise HTTPException(409, "Check the details and try again.")
        start, end = details["arrival"], details["departure"]
        if overlap(db, room.id, start, end):
            raise HTTPException(409, "Already booked")
        db.add(Booking(hotel_id=user.hotel_id, room_id=room.id, arrival=start, departure=end,
                       guest=details.get("guest")))
        issue.resolution = f"Booked {room.room_number}"
    issue.resolved_at, issue.resolved_by = now(), user.id
    db.commit()
    return {"ok": True}


# A production build can be served on the same origin as the API.
dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    from fastapi.responses import FileResponse

    @app.get("/guest", include_in_schema=False)
    @app.get("/login", include_in_schema=False)
    @app.get("/demo/", include_in_schema=False)
    @app.get("/demo", include_in_schema=False)
    def demo_page():
        return FileResponse(dist / "index.html")

    if os.getenv("BUTLER_PUBLIC_DEMO") == "1":
        @app.get("/", include_in_schema=False)
        def public_entry():
            return RedirectResponse("/demo", status_code=302, headers={"Cache-Control": "no-store"})

    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
