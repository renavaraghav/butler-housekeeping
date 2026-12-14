"""Local performance smoke test. No hotel database records are created."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.intake import classify


def check(text, expected):
    start = time.monotonic()
    items = classify(text, "en", {101, 102, 103}, 102, hotel_id=1)
    print(f"{time.monotonic()-start:.3f}s", [i.model_dump() for i in items], flush=True)
    assert all(item.room_number == 102 and item.priority == "normal" for item in items)
    assert sorted((i.type, i.team) for i in items) == sorted(expected)


if __name__ == "__main__":
    mixed = "Please bring extra towels. The AC is making a strange noise. Please skip cleaning today."
    routing = [("request", "Housekeeping"), ("complaint", "Maintenance"), ("note", "Housekeeping")]
    check("Please bring extra towels.", routing[:1])
    check(mixed, routing)
    check(mixed, routing)
    check("Room 102 needs extra towels. The AC is making a strange noise. Please skip cleaning today.", routing)

