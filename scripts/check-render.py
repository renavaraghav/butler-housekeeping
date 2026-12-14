"""Check the public demo over HTTPS after startup. Submit only fictional test messages."""
import argparse
import sys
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


def verify(url):
    with httpx.Client(base_url=url, follow_redirects=True, timeout=90, headers={"x-butler": "1"}) as client:
        for page in ("/demo", "/guest", "/api/health"):
            client.get(page).raise_for_status()
        client.post("/api/auth/demo").raise_for_status()
        initial = client.get("/api/workspace").raise_for_status().json()
        assert len(initial["rooms"]) == 10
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
        if failures:
            raise SystemExit("Hosted AI failed in: " + ", ".join(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    args = parser.parse_args()
    if not args.url.startswith("https://"):
        sys.exit("Use the hosted HTTPS URL.")
    verify(args.url.rstrip("/"))
