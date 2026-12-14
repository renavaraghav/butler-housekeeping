"""Use the workflow suite's disposable database, never the running hotel."""
from datetime import timedelta

from .test_workflows import client, room, state, change
from backend.main import hotel_today
from backend import intake


def test_passwordless_guest_and_notifications(client, monkeypatch):
    client.post("/api/auth/logout")
    assert client.post("/api/guest/start", json={"name":"Asha","room_number":999}).status_code == 422
    token = client.post("/api/guest/start", json={"name":" Asha ","room_number":103}).json()["token"]
    assert client.get("/api/workspace").status_code == 401
    payload = {"token":token, "client_id":"water-order", "quick":"water"}
    assert client.post("/api/guest/messages", json={**payload, "token":"x"*43}).status_code == 401
    for _ in range(2):
        assert client.post("/api/guest/messages", json=payload).json()=={"received": True}
    def extract(prompt, message, schema):
        assert "103" in message
        return intake.LocalResult(items=[("complaint","Maintenance","normal","AC noise","Check the AC."),
                                         ("note","Housekeeping","normal","No cleaning","Skip cleaning.")])
    monkeypatch.setenv("BUTLER_AI_PROVIDER","local")
    monkeypatch.setattr(intake,"structured",extract)
    text = "AC noise, please skip cleaning."
    assert client.post("/api/guest/messages", json={"token":token,"text":text,"client_id":"a-problem"}).status_code==202
    assert client.post("/api/guest/messages", json={"token":token,"text":"Room 102 needs water","client_id":"conflict"}).status_code==202
    assert client.get("/api/workspace").status_code == 401
    client.post("/api/auth/demo")
    data = state(client)
    assert len(data["messages"]) == 3
    assert data["messages"][0]["ai_processing_status"]=="review"
    assert data["messages"][1]["original_message"]==text
    assert all(m["guest_name"]=="Asha" and m["room_number"]==103 for m in data["messages"])
    r = room(client,103)
    tasks = [t for t in data["tasks"] if t["guest_request_id"]]
    assert sorted(t["type"] for t in tasks)==["complaint","note","request"]
    assert all(t["status"]=="pending" and t["room_id"]==r["id"] for t in tasks)
    change(client,r,"checkout")
    assert client.post("/api/guest/messages",json={**payload,"client_id":"expired-visit"}).status_code==401
    intake.local_items.cache_clear()


def test_history_booking_and_overlap(client):
    r = room(client,101)
    event = change(client,r,"tidy").json()
    client.post("/api/undo/"+event["undo"])
    assert [e["status"] for e in state(client)["events"]]==["dirty","ready"]
    def book(arrival, departure):
        def date(n):
            return (hotel_today()+timedelta(days=n)).isoformat()
        return client.post("/api/bookings",json={"room_id":r["id"],"arrival":date(arrival),"departure":date(departure)})
    assert book(-1,2).status_code==422
    assert book(2,2).status_code==422
    assert book(1,4).status_code==201
    assert book(3,5).status_code==409
    assert book(4,5).status_code==201
    assert room(client,101)["status"]=="ready"
    bookings=state(client)["bookings"]
    assert len(bookings)==2
    assert client.post("/api/bookings/"+str(bookings[0]["id"])+"/cancel").is_success
    assert len(state(client)["bookings"])==1

