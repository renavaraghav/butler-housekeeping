"""Replay first-time local classifications and check abstentions before timing the HTTP API."""
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend import rapid

# Last word is the intended route. Only three families are eligible for the small model.
CASES = [
    ("en", "The shower drain is clogged. Could you send someone to fix it?", "maintenance"),
    ("hi", "बाथरूम के नल से लगातार पानी टपक रहा है।", "maintenance"),
    ("ta", "இரண்டு புதிய தலையணை உறைகளை அனுப்ப முடியுமா?", "supplies"),
    ("te", "బాత్రూమ్ లైట్ వెలగడం లేదు.", "maintenance"),
    ("bn", "আমাকে তিনটি অতিরিক্ত কম্বল পাঠাতে পারবেন?", "supplies"),
    ("kn", "ನನ್ನ ಕೋಣೆಯ ಫ್ಯಾನ್ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ.", "maintenance"),
    ("ml", "മുറിയിലേക്ക് രണ്ട് അധിക പുതപ്പുകൾ കൊണ്ടുവരാമോ?", "supplies"),
    ("ja", "洗面台の水が流れません。", "maintenance"),
    ("en", "Could you drop off three large bathrobes by my door?", "supplies"),
    ("hi", "आज दोपहर मेरे कमरे की सफाई मत कीजिए।", "skip"),
    ("ta", "அறையில் மின்விசிறி வேலை செய்யவில்லை.", "maintenance"),
    ("te", "దయచేసి రెండు అదనపు దుప్పట్లు పంపించండి.", "supplies"),
    ("bn", "ঘরের এসি থেকে পানি পড়ছে।", "maintenance"),
    ("kn", "ನನಗೆ ಎರಡು ಹೆಚ್ಚುವರಿ ದಿಂಬುಗಳನ್ನು ಕಳುಹಿಸಬಹುದೇ?", "supplies"),
    ("ml", "നാളെ മുറി വൃത്തിയാക്കരുത്.", "skip"),
    ("ja", "今夜は部屋の掃除をしないでください。", "skip"),
    ("en", "Please do not bring any bedsheets.", "unknown"),
    ("en", "We could use a bath mat and the kettle is broken.", "unknown"),
    ("en", "Can you send one at noon?", "unknown"),
    ("en", "The neighbors are blasting music.", "noise"),
    ("en", "The hair dryer keeps switching off after a minute.", "maintenance"),
    ("en", "There's mold on the shower curtain.", "dirty"),
    ("en", "Could you vacuum under the bed after lunch?", "clean"),
    ("en", "Please don't make the bed tomorrow morning.", "skip"),
]


def main():
    wrong, fast, fallback = [], 0, 0
    for index, (lang, text, target) in enumerate(CASES):
        start = time.perf_counter()
        item = rapid.classify(text, 102, hotel_id=1)
        duration = time.perf_counter() - start
        if item:
            actual = {"request": "supplies", "complaint": "maintenance", "note": "skip"}[item.type]
            if actual != target or item.description != text or lang not in item._copies:
                wrong.append(index)
            fast += int(duration < 5)
        else:
            actual = "full-model"
            fallback += 1
        print(index, lang, target, actual, round(duration, 3), flush=True)
    print("Under 5 seconds:", fast, "Deferred:", fallback, "Incorrect:", wrong)
    assert not wrong


if __name__ == "__main__":
    main()

