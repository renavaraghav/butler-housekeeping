"""Regenerate the common-issue cache from Qwen. Review the diff before shipping it."""
import json
import sys
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.intake import Kind, Team, StrictModel, structured

# Synthetic, independent clauses only. Never include guest data in this file.
SAMPLES = {
    "towel": "Please bring extra towels.",
    "water": "Please send bottled water.",
    "pillow": "May I have extra pillows?",
    "skip": "Please skip cleaning today.",
    "noise": "The AC is making a strange noise.",
    "cooling": "My air conditioner isn't cooling.",
    "clean": "Please clean my room.",
    "leak": "The bathroom tap is leaking.",
    "shampoo": "Please bring shampoo.",
    "soap": "Please bring extra soap.",
    "sheets": "Can I have fresh bed sheets?",
}


class Routing(StrictModel):
    items: list[tuple[Kind, Team, Literal["normal", "low", "high"]]]


def main():
    result = structured(
        "Classify each independent hotel message in input order. Return one [type,team,priority] per message. "
        "Problems are complaints. Skipping cleaning is a note. An instruction to clean a room MUST be type cleaning. Amenity deliveries are requests. "
        "Use normal unless urgent. Route AC or plumbing complaints to Maintenance, supplies and "
        "cleaning preferences to Housekeeping.",
        json.dumps(list(SAMPLES.values())), Routing)
    routes = {}
    for (key, text), (kind, team, priority) in zip(SAMPLES.items(), result.items, strict=True):
        expected = {"skip": "note", "clean": "cleaning", "noise": "complaint",
                    "cooling": "complaint", "leak": "complaint"}.get(key, "request")
        if (kind, team, priority) != (expected, "Maintenance" if expected == "complaint" else "Housekeeping", "normal"):
            raise ValueError((text, kind, team, priority))
        routes[key] = dict(example=text, type=kind, team=team, priority=priority)
    (ROOT / "backend/common_routes.json").write_text(json.dumps(routes, indent=2) + "\n", encoding="utf-8")
    print("Validated and cached", len(routes), "synthetic classifications.")


if __name__ == "__main__":
    main()

