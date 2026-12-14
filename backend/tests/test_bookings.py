import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .test_workflows import client, state, room, change


def test_official_sample(client):
    events = [json.loads(line) for line in Path(__file__).with_name("events.jsonl").read_text().splitlines()]
    endpoint = "/api/booking-events"
    result = [client.post(endpoint,json=e).json() for e in events]
    assert [r["outcome"] for r in result] == ["applied","duplicate","applied","ignored"]
    assert room(client,101)["status"] == "dirty"
    assert room(client,102)["status"] == "occupied"
    data = state(client)
    assert len([t for t in data["tasks"] if t["room_id"]==room(client,101)["id"] and t["type"]=="cleaning"]) == 1
    assert {r["reason"] for r in data["booking_reviews"]} == {"Check-in before cleaning","Late booking update"}
    assert all(e["outcome"]=="duplicate" for e in client.post(endpoint,json=events).json())
    assert state(client)["tasks"] == data["tasks"]
    cancelled = next(t for t in data["tasks"] if t["status"]=="cancelled")
    assert client.post(f"/api/tasks/{cancelled['id']}/complete").status_code==409
    assert room(client,102)["status"] == "occupied"
    assert client.post(endpoint,json={**events[0], "room":"102"}).json()["outcome"]=="review"
    assert room(client,102)["status"]=="occupied"


def test_full_cycle_and_stale_checkin(client):
    r=room(client,103)
    for action,status in [("checkout","dirty"),("clean","ready"),("checkin","occupied")]:
        before=r
        r=change(client,r,action).json()["room"]
        assert r["status"]==status
    assert change(client,before,"checkin").status_code==409
    assert state(client)["booking_reviews"][0]["reason"]=="Double check-in"
    newer=change(client,r,"checkout").json()["room"]
    assert newer["status"]=="dirty"
    assert len([t for t in state(client)["tasks"] if t["room_id"]==r["id"] and t["status"]=="pending" and t["turnover"]])==1


def test_two_bookings_one_room(client):
    tomorrow = state(client)["today"]
    r=room(client,101)
    def book(name):
        payload=dict(room_id=r["id"],arrival=tomorrow,departure="2099-01-01",guest=name,request_id="booking-"+name)
        return client.post("/api/bookings",json=payload).status_code
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(book,["Asha","Mira"]))==[201,409]
    data=state(client)
    assert len(data["bookings"])==len(data["booking_reviews"])==1
    original=data["bookings"][0]
    assert book(original["guest"])==201
    issue=data["booking_reviews"][0]
    assert issue["details"]["guest"] != original["guest"]
    path=f"/api/booking-reviews/{issue['id']}/resolve"
    assert client.post(path,json={"room_id":r["id"]}).status_code==409
    assert client.post(path,json={"room_id":room(client,104)["id"]}).is_success
    assert client.post(path,json={}).status_code==409
    assert not state(client)["booking_reviews"]
    assert len(state(client)["bookings"])==2


def test_manager_checkin_undo_and_access(client):
    r=room(client,101)
    result=change(client,r,"checkin").json()
    assert client.post("/api/undo/"+result["undo"]).json()["status"]=="ready"
    assert client.post("/api/staff",json=dict(name="Worker",email="worker@demo.example",password="staff-example",role="cleaner")).is_success
    assert client.post("/api/auth/login",json=dict(identifier="worker@demo.example",password="staff-example")).is_success
    assert change(client,room(client,101),"checkin").status_code==403
    assert client.post("/api/booking-events",json=[]).status_code==403
    assert room(client,101)["status"]=="ready"

