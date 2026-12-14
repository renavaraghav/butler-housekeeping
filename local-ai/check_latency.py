"""Measure receipts AND durable staff-visible results in an isolated hotel on loopback."""
import subprocess
import sys
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check_languages import MESSAGES

# Different from the initial model comparison. Exercise genuine first submissions.
UNSEEN = [
    ("en", "The reading lamp above my bed has started flickering.", "complaint"),
    ("hi", "क्या आप मेरे कमरे में एक गर्म कंबल भेज सकते हैं?", "request"),
    ("ta", "குளியலறை குழாய் சொட்டுகிறது.", "complaint"),
    ("te", "నాకు మూడు అదనపు దిండ్లు కావాలి.", "request"),
    ("bn", "আমার ঘরের ফ্যান কাজ করছে না।", "complaint"),
    ("kn", "ದಯವಿಟ್ಟು ಎರಡು ಹೊದಿಕೆಗಳನ್ನು ತನ್ನಿ.", "request"),
    ("ml", "മുറിയിലെ ലൈറ്റ് കത്തുന്നില്ല.", "complaint"),
    ("ja", "明日の朝は清掃不要です。", "note"),
]


def measure(client, text, expected, lang="en", guest=None):
    payload = {"text": text, "client_id": uuid4().hex}
    if guest:
        payload.update(token=guest)
    else:
        payload.update(room_number=102, language=lang)
    start = time.perf_counter()
    response = client.post("/guest/messages" if guest else "/messages?defer=true", json=payload)
    response.raise_for_status()
    receipt = time.perf_counter() - start
    while time.perf_counter() - start < 450:
        state = client.get("/workspace").raise_for_status().json()
        message = state["messages"][0]
        assert message["original_message"] == text
        if message["ai_processing_status"] != "processing":
            break
        time.sleep(.12)
    elapsed = time.perf_counter() - start
    print(f"{lang} {'guest' if guest else 'staff'} saved {receipt:.3f}s, result {elapsed:.3f}s", flush=True)
    assert message["ai_processing_status"] == "processed"
    tasks = [task for task in state["tasks"] if task["guest_request_id"] == message["id"]]
    assert sorted(t["type"] for t in tasks) == sorted(expected)
    room = next(r for r in state["rooms"] if r["room_number"] == 102)
    assert all(t["room_id"] == room["id"] and t["status"] == "pending" for t in tasks)
    assert all(t["assigned_to"] == ("Maintenance" if t["type"] == "complaint" else "Housekeeping") for t in tasks)
    if "--unseen" in sys.argv and (lang, text, expected[0]) in UNSEEN:
        print("  Verbatim source stored:", all(t["description"] == text and lang in t["translations"] for t in tasks), flush=True)
    return elapsed


def run(client):
    for _ in range(100):
        try:
            client.get("/health").raise_for_status()
            break
        except httpx.ConnectError:
            time.sleep(.25)
    client.post("/auth/demo").raise_for_status()
    token = client.post("/guest/start", json={"name": "Asha", "room_number": 102}).raise_for_status().json()["token"]
    if "--unseen" in sys.argv:
        timings = [measure(client, text, [kind], lang, token if i % 2 else None)
                   for i, (lang, text, kind) in enumerate(UNSEEN)]
        print("Unseen, under five seconds:", sum(t < 5 for t in timings), "/", len(timings))
        return
    mixed = ["request", "complaint", "note"]
    example = "Can I have extra towels, and please skip cleaning today."
    timings = [measure(client, example, ["request", "note"], guest=token)]
    for lang, text in MESSAGES.items():
        expected = mixed if lang == "en" else ["request"]
        timings.append(measure(client, text, expected, lang))
        timings.append(measure(client, text, expected, lang, guest=token))
    print("Fastest / slowest across 17 common submissions:", round(min(timings),3), round(max(timings),3))
    if "--fresh" in sys.argv:
        text = "The shower drain is clogged. Could you send someone to fix it?"
        print("Fresh local model, then identical repeat", flush=True)
        for _ in range(2):
            measure(client, text, ["complaint"])
    assert max(timings) < 5, "A common submission exceeded five seconds."


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        host = "127.0.0.1"
        import socket
        with socket.socket() as s:
            s.bind((host, 0))
            port = s.getsockname()[1]
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--host", host,
                                   "--port", str(port), "--log-level", "warning"], cwd=ROOT,
                                  env={**os.environ, "BUTLER_DB_PATH": str(Path(directory)/"latency.db"),
                                       "BUTLER_AI_PROVIDER": "local", "BUTLER_FAST_LOCAL": "1"})
        try:
            with httpx.Client(base_url=f"http://{host}:{port}/api", headers={"x-butler": "1"},
                              trust_env=False, timeout=15) as client:
                run(client)
        finally:
            server.terminate()
            server.wait()
            # The Windows venv launcher exits just before its worker releases SQLite.
            time.sleep(.6)

