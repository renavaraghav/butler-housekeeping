"""Check eight synthetic messages through Butler's local intake pipeline."""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.intake import classify

MESSAGES = {
    "en": "Room 102 needs extra towels. The AC is making a strange noise. Please skip cleaning today.",
    "hi": "कमरा 102 में दो अतिरिक्त तौलिए चाहिए।",
    "ta": "அறை 102-க்கு இரண்டு கூடுதல் துண்டுகள் வேண்டும்.",
    "te": "గది 102కి రెండు అదనపు తువ్వాళ్లు కావాలి.",
    "bn": "১০২ নম্বর ঘরের জন্য দুটি অতিরিক্ত তোয়ালে চাই।",
    "kn": "ಕೊಠಡಿ 102ಕ್ಕೆ ಎರಡು ಹೆಚ್ಚುವರಿ ಟವೆಲ್‌ಗಳು ಬೇಕು.",
    "ml": "102-ാം മുറിയിലേക്ക് രണ്ട് അധിക ടവലുകൾ വേണം.",
    "ja": "１０２号室に追加のタオルを二枚お願いします。",
}


def main():
    failures = []
    native = "--native" in sys.argv
    scripts = {
        "hi": (0x0900, 0x097F), "ta": (0x0B80, 0x0BFF), "te": (0x0C00, 0x0C7F),
        "bn": (0x0980, 0x09FF), "kn": (0x0C80, 0x0CFF), "ml": (0x0D00, 0x0D7F), "ja": (0x3040, 0x30FF),
    }
    for language, message in MESSAGES.items():
        started = time.monotonic()
        try:
            items = classify(message, language if native else "en", {101, 102, 103})
            kinds = sorted(item.type for item in items)
            expected = ["complaint", "note", "request"] if language == "en" else ["request"]
            grounded = all(item.room_number == 102 for item in items)
            understood = any("towel" in (i.title + " " + i.description).casefold() for i in items)
            if native and language != "en":
                lower, upper = scripts[language]
                understood = all(any(lower <= ord(c) <= upper for c in item.title + item.description) for item in items)
            if language == "en":
                understood = understood and next(i for i in items if i.type == "complaint").team == "Maintenance"
            if kinds != expected or not grounded or not understood:
                failures.append(language)
            print(language, json.dumps([i.model_dump() for i in items], ensure_ascii=True), flush=True)
        except Exception as exc:
            failures.append(language)
            print(language, type(exc).__name__, flush=True)
        print(f"  {time.monotonic() - started:.1f} s", flush=True)
    if failures:
        raise SystemExit("Review model outputs for " + ", ".join(failures))
    print("All eight messages produced the expected classifications and output language.")


if __name__ == "__main__":
    main()
