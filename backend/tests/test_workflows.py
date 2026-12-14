import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

scratch = TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BUTLER_DB_PATH"] = str(Path(scratch.name) / "test.sqlite3")
test_postgres = os.getenv("BUTLER_TEST_POSTGRES_URL")
if test_postgres:
    url = make_url(test_postgres)
    # The suite drops tables. Restrict it to a dedicated loopback test database.
    if url.host != "127.0.0.1" or url.database != "butler_test":
        raise ValueError("Use a disposable loopback PostgreSQL database named butler_test.")
os.environ["BUTLER_POSTGRES_URL"] = test_postgres or ""
from backend import intake
from backend.database import Base, Hotel, User, engine, hash_password
from backend.main import app


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app, headers={"x-butler": "1"}) as client:
        assert client.post("/api/auth/demo").is_success
        yield client
    engine.dispose()


def state(client):
    return client.get("/api/workspace").json()


def room(client, number):
    return next(r for r in state(client)["rooms"] if r["room_number"] == number)


def change(client, r, action):
    return client.post(f"/api/rooms/{r['id']}/status/{action}", json={"version": r["version"]})


def test_checkout_clean_and_undo(client):
    occupied = room(client, 103)
    assert change(client, occupied, "clean").status_code == 409
    out = change(client, occupied, "checkout").json()
    assert out["room"]["status"] == "dirty"
    turnover = next(t for t in state(client)["tasks"] if t["room_id"] == occupied["id"] and t["turnover"])
    assert turnover["status"] == "pending"
    done = client.post(f"/api/tasks/{turnover['id']}/complete").json()
    assert done["room"]["status"] == "ready"
    completed = next(t for t in state(client)["tasks"] if t["id"] == turnover["id"])
    assert completed["completed_at"] and completed["status"] == "completed"
    assert client.post("/api/undo/"+out["undo"]).status_code == 409
    assert client.post("/api/undo/"+done["undo"]).json()["status"] == "dirty"
    assert next(t for t in state(client)["tasks"] if t["id"] == turnover["id"])["status"] == "pending"


def test_concurrent_duplicate_checkout(client):
    r = room(client, 103)
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(lambda _: change(client, r, "checkout").status_code, range(2)))
    assert sorted(codes) == [200, 409]
    assert len([t for t in state(client)["tasks"] if t["room_id"] == r["id"] and t["turnover"]]) == 1


def test_tidy_and_clean_leave_complaint_open(client):
    r = room(client, 101)
    dirty = change(client, r, "tidy").json()["room"]
    assert change(client, dirty, "clean").json()["room"]["status"] == "ready"
    assert client.get("/api/complaints").json()[0]["status"] == "pending"


def message(client, txt, ident="synthetic-message"):
    return client.post("/api/messages", json={"text": txt, "client_id": ident, "language": "hi"}).json()


def item(kind, title, team="Housekeeping", number=102):
    return intake.ExtractedItem(room_number=number, type=kind, title=title, description=title, priority="normal", team=team)


def test_selected_room_routes_without_editing_message(client, monkeypatch):
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "local")
    monkeypatch.setattr(intake, "structured", lambda *_: pytest.fail("Expected instant match"))
    payload = dict(client_id="room-choice", language="en", room_number=102, text="Two towels please.")
    record = client.post("/api/messages", json=payload).json()
    assert record["ai_processing_status"] == "processed"
    assert record["original_message"] == payload["text"] and record["room_number"] == 102
    tasks = [t for t in state(client)["tasks"] if t["guest_request_id"] == record["id"]]
    assert [t["room_id"] for t in tasks] == [room(client, 102)["id"]]
    assert client.post("/api/messages", json={**payload, "room_number": 101}).status_code == 409


@pytest.mark.parametrize("text", ["Don't send towels.", "Water after 9 pm", "No more pillows",
                                  "Water and pillows", "Room 102 needs towels. Skip cleaning.",
                                  "Bring water ASAP", "Please bring 2 towels, not 3."])
def test_routine_matching_requires_a_complete_unqualified_order(text):
    assert intake.routine_item(text, 102) is None


def test_compact_cache_is_scoped_and_writes_each_request(client, monkeypatch):
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "local")
    intake.local_items.cache_clear()
    calls = []
    def extract(prompt, text, schema):
        assert schema is intake.LocalResult
        calls.append(text)
        return schema(items=[("complaint", "Maintenance", "normal", "Leaking tap", "Check the bathroom tap.")])
    monkeypatch.setattr(intake, "structured", extract)
    text = "The bathroom tap leaks."
    for ident in ("client-001", "client-002"):
        payload = dict(text=text, language="en", client_id=ident, room_number=102)
        assert client.post("/api/messages", json=payload).json()["ai_processing_status"] == "processed"
    assert len(calls) == 1
    assert len([task for task in state(client)["tasks"] if task["guest_request_id"]]) == 2
    intake.classify(text, "en", {102}, 102, hotel_id=999)
    assert len(calls) == 2
    intake.local_items.cache_clear()


def test_unclear_compact_items_are_not_cached(client, monkeypatch):
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "local")
    monkeypatch.setattr(intake, "structured", lambda *args: intake.LocalResult(items=[]))
    payload = dict(text="Room 102 please sort that out.", language="en", client_id="unclear-1")
    assert client.post("/api/messages", json=payload).json()["ai_processing_status"] == "review"
    assert intake.local_items.cache_info().currsize == 0


@pytest.mark.parametrize("number,txt", [(102, "Room १०१ needs water."), (999, "Water, please.")])
def test_conflicting_or_invalid_selection_needs_review(client, monkeypatch, number, txt):
    monkeypatch.setattr(intake, "structured", lambda *_: pytest.fail("Should not call AI"))
    payload = dict(client_id="check-room", language="en", room_number=number, text=txt)
    record = client.post("/api/messages", json=payload).json()
    assert record["ai_processing_status"] == "review"
    assert record["room_number"] == number and record["original_message"] == txt
    assert not any(t["guest_request_id"] == record["id"] for t in state(client)["tasks"])


def test_structured_intake_and_replay(client, monkeypatch):
    items = [item("request", "तौलिये दें"), item("complaint", "एसी जाँचें", "Maintenance"), item("note", "आज सफाई न करें")]
    monkeypatch.setattr(intake, "structured", lambda *args: intake.Classification(translated_message="Synthetic test message", needs_review=False, items=items))
    text = "Room १०२ needs towels. AC rattles. Skip cleaning today."
    record = message(client, text)
    assert record["ai_processing_status"] == "processed"
    assert message(client, text)["id"] == record["id"]
    added = [t for t in state(client)["tasks"] if t["guest_request_id"] == record["id"]]
    assert len(added) == 3
    assert all(t["status"] == "pending" and t["translations"]["hi"]["title"] for t in added)
    assert {t["type"] for t in added} == {"request", "complaint", "note"}
    assert state(client)["messages"][0]["original_message"] == text


@pytest.mark.parametrize("txt", ["Water, please.", "Room 999 needs water.", "Room 102, do the thing."])
def test_manual_review(client, monkeypatch, txt):
    monkeypatch.setattr(intake, "structured", lambda *args: intake.Classification(translated_message="Synthetic test message", needs_review=True, items=[]))
    saved = message(client, txt)
    assert saved["ai_processing_status"] == "review"
    assert client.get("/api/reviews").json()[0]["original_message"] == txt
    draft = dict(room_id=room(client, 102)["id"], type="note", title="Staff follow-up", description="Ask guest for details.",
                 assigned_to="Front desk", priority="normal")
    assert client.post(f"/api/reviews/{saved['id']}", json={"items": [draft, {**draft, "room_id": 999}]}).status_code == 404
    assert not any(t["guest_request_id"] == saved["id"] for t in state(client)["tasks"])
    assert client.post(f"/api/reviews/{saved['id']}", json={"items": [draft]}).json()["ai_processing_status"] == "reviewed"
    assert not client.get("/api/reviews").json()


@pytest.mark.parametrize("bad", ["failure", "invalid", "invented-room", "wrong-language"])
def test_provider_failures_preserve_source(client, monkeypatch, bad):
    def broken(*_):
        if bad == "failure":
            raise RuntimeError("offline")
        if bad == "invalid":
            return intake.Classification.model_validate_json('{"bad":1}')
        number = 102 if bad == "wrong-language" else 101
        return intake.Classification(translated_message="Synthetic test message", needs_review=False, items=[item("request", "Towels", number=number)])
    monkeypatch.setattr(intake, "structured", broken)
    # Force fresh inference rather than reusing a reviewed amenity classification.
    assert message(client, "Room 102 needs towels after 8 pm.")["ai_processing_status"] == "review"


def test_hotel_isolation_and_staff_login(client):
    with Session(engine) as db:
        other = Hotel(name="Other hotel", demo=False)
        db.add(other)
        db.flush()
        db.add(User(hotel_id=other.id, email="test@other.example", phone="1234567890", role="cleaner",
                    name="Test staff", password_hash=hash_password("secret-password")))
        db.commit()
    ident = room(client, 101)["id"]
    assert client.post("/api/auth/login", json={"identifier":"1234567890","password":"secret-password"}).is_success
    assert state(client)["rooms"] == []
    assert client.get(f"/api/rooms/{ident}").status_code == 404
    assert client.post("/api/staff", json={"email":"new@test.example","name":"New","password":"abcdefghij","role":"staff"}).status_code == 403
    client.post("/api/auth/logout")
    assert client.get("/api/rooms").status_code == 401


def test_seed_and_assign_cleaner(client):
    s = state(client)
    assert len(s["rooms"]) == 10 and {r["floor"] for r in s["rooms"]} == {1,2,3}
    r = room(client, 102)
    cleaner = next(p for p in s["staff"] if p["role"] == "cleaner")
    assert client.post(f"/api/rooms/{r['id']}/assign", json={"version":r["version"], "cleaner_id":cleaner["id"]}).is_success
    assert next(t for t in state(client)["tasks"] if t["room_id"] == r["id"] and t["turnover"])["assigned_to"] == cleaner["name"]


def test_manager_creates_staff_account(client):
    result = client.post("/api/staff", json={
        "name": "Test Cleaner", "email": "cleaner@test.example",
        "phone": "+919999888877", "password": "local-test-pass", "role": "cleaner",
    })
    assert result.status_code == 201
    assert "password_hash" not in result.json()
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={
        "identifier": "+919999888877", "password": "local-test-pass",
    }).is_success
    assert len(state(client)["rooms"]) == 10
    assert state(client)["user"]["role"] == "cleaner"

