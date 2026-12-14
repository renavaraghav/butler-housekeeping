"""Check the public demo over HTTPS after startup. Submit only fictional test messages."""
import argparse
import sys
from datetime import date, timedelta
from time import perf_counter
from uuid import uuid4

import httpx

SAMPLES = (
    ("en", "The reading lamp above my bed has started flickering.", "complaint", "Maintenance"),
    ("hi", "क्या आप मेरे कमरे में एक गर्म कंबल भेज सकते हैं?", "request", "Housekeeping"),
    ("ta", "குளியலறை குழாய் சொட்டுகிறது.", "complaint", "Maintenance"),
    ("te", "నాకు మూడు అదనపు దిండ్లు కావాలి.", "request", "Housekeeping"),
    ("bn", "আমার ঘরের ফ্যান কাজ করছে না।", "complaint", "Maintenance"),
    ("kn", "ದಯವಿಟ್ಟು ಎರಡು ಹೊದಿಕೆಗಳನ್ನು ತನ್ನಿ.", "request", "Housekeeping"),
    ("ml", "മുറിയിലെ ലൈറ്റ് കത്തുന്നില്ല.", "complaint", "Maintenance"),
    ("ja", "明日の朝は清掃不要です。", "note", "Housekeeping"),
)


def submit(client, text, lang="en", room_number=102):
    payload = {"text": text, "language": lang, "room_number": room_number, "client_id": uuid4().hex}
    return client.post("/api/messages", json=payload).raise_for_status().json()


def check_turnover(client, initial):
    room = next(room for room in initial["rooms"] if room["room_number"] == 101)
    assert room["status"] == "ready", "Run the turnover check with demo room 101 ready."
    path = f"/api/rooms/{room['id']}"
    original_cleaner = room["assigned_cleaner_id"]
    cleaner = next(user for user in initial["staff"] if user["role"] == "cleaner" and user["id"] != original_cleaner)
    room = client.post(path + "/assign", json={"version": room["version"], "cleaner_id": cleaner["id"]}).raise_for_status().json()
    assert room["assigned_cleaner_id"] == cleaner["id"]
    for action, expected in (("tidy", "dirty"), ("clean", "ready"), ("checkin", "occupied"), ("checkout", "dirty")):
        room = client.post(path + "/status/" + action, json={"version": room["version"]}).raise_for_status().json()["room"]
        assert room["status"] == expected
    detail = client.get(path).raise_for_status().json()
    pending = [task for task in detail["tasks"] if task["turnover"] and task["status"] == "pending"]
    assert len(pending) == 1 and pending[0]["assigned_to"] == cleaner["name"]
    client.post(f"/api/tasks/{pending[0]['id']}/complete").raise_for_status()
    detail = client.get(path).raise_for_status().json()
    assert detail["status"] == "ready"
    assert any(task["id"] == pending[0]["id"] and task["completed_at"] for task in detail["tasks"])
    assert any(task["type"] == "complaint" and task["status"] == "pending" for task in detail["tasks"])
    client.post(path + "/assign", json={"version": detail["version"], "cleaner_id": original_cleaner}).raise_for_status()
    print("PASS: room details, assignment, tidy, check-in, checkout and cleaning task completion", flush=True)


def check_guest_and_booking(client, initial):
    room = next(room for room in initial["rooms"] if room["room_number"] == 103)
    guest_name = f"Demo test {uuid4().hex[:8]}"
    visit = client.post("/api/guest/start", json={"name": guest_name, "room_number": 103}).raise_for_status().json()
    payload = {"token": visit["token"], "quick": "towels", "client_id": uuid4().hex}
    assert client.post("/api/guest/messages", json=payload).raise_for_status().json() == {"received": True}
    workspace = client.get("/api/workspace").raise_for_status().json()
    message = next(item for item in workspace["messages"] if item["guest_name"] == guest_name)
    request = next(task for task in client.get("/api/requests").raise_for_status().json() if task["guest_request_id"] == message["id"])
    assert request["status"] == "pending" and request["room_id"] == room["id"]
    client.post(f"/api/tasks/{request['id']}/complete").raise_for_status()

    arrival = date.fromisoformat(initial["today"]) + timedelta(days=60)
    stay = {"room_id": room["id"], "guest": guest_name, "arrival": arrival.isoformat(),
            "departure": (arrival + timedelta(days=1)).isoformat(), "request_id": uuid4().hex}
    client.post("/api/bookings", json=stay).raise_for_status()
    assert client.post("/api/bookings", json=stay).raise_for_status().json().get("duplicate")
    overlap = {**stay, "guest": guest_name + " overlap", "request_id": uuid4().hex}
    assert client.post("/api/bookings", json=overlap).status_code == 409
    workspace = client.get("/api/workspace").raise_for_status().json()
    issue = next(item for item in workspace["booking_reviews"] if item["details"].get("guest") == overlap["guest"])
    assert issue["reason"] == "Already booked"
    client.post(f"/api/booking-reviews/{issue['id']}/resolve", json={}).raise_for_status()
    booking = next(item for item in workspace["bookings"] if item["guest"] == guest_name)
    client.post(f"/api/bookings/{booking['id']}/cancel").raise_for_status()
    print("PASS: guest confirmation, staff request, booking retry and conflict review", flush=True)


def verify(url):
    with httpx.Client(base_url=url, follow_redirects=True, timeout=90, headers={"x-butler": "1"}) as client:
        for page in ("/demo", "/guest", "/api/health"):
            client.get(page).raise_for_status()
        client.post("/api/auth/demo").raise_for_status()
        initial = client.get("/api/workspace").raise_for_status().json()
        assert len(initial["rooms"]) == 10
        assert {101, 102, 103} <= {room["room_number"] for room in initial["rooms"]}
        check_turnover(client, initial)
        check_guest_and_booking(client, initial)
        room_id = next(room["id"] for room in initial["rooms"] if room["room_number"] == 102)
        failures = []
        for lang, text, kind, team in SAMPLES:
            start = perf_counter()
            result = submit(client, text, lang)
            elapsed = perf_counter() - start
            workspace = client.get("/api/workspace").raise_for_status().json()
            tasks = [t for t in workspace["tasks"] if t["guest_request_id"] == result["id"]]
            actual = {(t["type"], t["assigned_to"], t["room_id"], t["status"]) for t in tasks}
            correct = (result["original_message"] == text and result["ai_processing_status"] == "processed"
                       and len(tasks) == 1 and actual == {(kind, team, room_id, "pending")}
                       and lang in (tasks[0]["translations"] or {}))
            print(f"{lang}: {'PASS' if correct else 'FAIL'} ({elapsed:.2f}s)", flush=True)
            if not correct:
                failures.append(lang)
        sample = "Can I have extra towels, and please skip cleaning today."
        result = submit(client, sample)
        workspace = client.get("/api/workspace").raise_for_status().json()
        task_types = sorted(t["type"] for t in workspace["tasks"] if t["guest_request_id"] == result["id"])
        assert task_types == ["note", "request"]
        review = submit(client, "Please bring water.", room_number=None)
        assert review["ai_processing_status"] == "review"
        assert any(r["id"] == review["id"] for r in client.get("/api/reviews").raise_for_status().json())
        manual = {"room_id": room_id, "type": "request", "title": "Provide water",
                  "description": "Bring water to room 102.", "priority": "normal", "assigned_to": "Housekeeping"}
        reviewed = client.post(f"/api/reviews/{review['id']}", json={"items": [manual]}).raise_for_status().json()
        assert reviewed["ai_processing_status"] == "reviewed"
        print("PASS: assignment message split and manual review", flush=True)
        if failures:
            raise SystemExit("Hosted AI failed in: " + ", ".join(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    args = parser.parse_args()
    if not args.url.startswith("https://"):
        sys.exit("Use the hosted HTTPS URL.")
    verify(args.url.rstrip("/"))
