"""Regression tests for cached routing versus fresh inference."""
import pytest

from .test_workflows import client, room, state
from backend import common, intake, rapid


def test_bengali_sentence_punctuation_and_room_validation(monkeypatch):
    monkeypatch.setenv("BUTLER_FAST_LOCAL", "1")
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "local")
    monkeypatch.setattr(rapid, "infer", lambda hotel, original, hint: hint)
    monkeypatch.setattr(intake, "structured", lambda *_: pytest.fail("Unexpected full inference"))
    original = "আমার ঘরের ফ্যান কাজ করছে না।"
    item, = intake.classify(original, "bn", {102}, 102)
    assert (item.type, item.team, item.description) == ("complaint", "Maintenance", original)
    assert set(item._copies) == {"bn"}
    with pytest.raises(ValueError):
        intake.classify(original, "bn", {102}, 999)


@pytest.mark.parametrize("text", [
    "Please don't bring any blankets.",
    "The shower is not broken.",
    "The tap is leaking and I need tissues.",
    "Please do not skip cleaning today.",
    "Could you send me a bathrobe urgently?",
    "No one has fixed my broken fan.",
])
def test_unfamiliar_guard(text):
    assert rapid.candidate(common.normalize(text), "en") is None


def test_fast_classifier_requires_complete_consistent_scores():
    def scores(values):
        return {"completion_probabilities": [{"top_probs": [
            {"token": label, "prob": value} for label, value in zip(rapid.LABELS, values)
        ]}]}
    result = scores([0.8, 0.1, 0.05, 0.05])
    assert rapid.agrees(result, 1)
    assert not rapid.agrees(result, 2)
    assert not rapid.agrees(scores([0.4, 0.3, 0.2, 0.1]), 1)
    assert not rapid.agrees(scores([1.0]), 1)
    assert not rapid.agrees(scores([float("nan"), 0.1, 0.2, 0.1]), 1)


EXAMPLES = {
    "en": "Two extra towels. The AC is making a strange noise. Please skip cleaning today.",
    "hi": "दो अतिरिक्त तौलिए चाहिए। एसी से अजीब आवाज़ आ रही है। आज सफाई न करें।",
    "ta": "இரண்டு கூடுதல் துண்டுகள் வேண்டும். ஏசியில் விநோத சத்தம் வருகிறது. இன்று சுத்தம் செய்ய வேண்டாம்.",
    "te": "రెండు అదనపు తువ్వాళ్లు కావాలి. ఏసీ నుండి వింత శబ్దం వస్తోంది. ఈ రోజు శుభ్రం చేయవద్దు.",
    "bn": "দুটি অতিরিক্ত তোয়ালে চাই। এসিতে অদ্ভুত আওয়াজ হচ্ছে। আজ পরিষ্কার করবেন না।",
    "kn": "ಎರಡು ಹೆಚ್ಚುವರಿ ಟವೆಲ್‌ಗಳು ಬೇಕು. ಎಸಿಯಿಂದ ವಿಚಿತ್ರ ಶಬ್ದ ಬರುತ್ತಿದೆ. ಇಂದು ಸ್ವಚ್ಛಗೊಳಿಸಬೇಡಿ.",
    "ml": "രണ്ട് അധിക ടവലുകൾ വേണം. എസിയിൽ നിന്ന് വിചിത്രമായ ശബ്ദം വരുന്നു. ഇന്ന് വൃത്തിയാക്കേണ്ട.",
    "ja": "追加のタオルを二枚お願いします。エアコンから異音がします。本日の清掃は不要です。",
}


@pytest.mark.parametrize("language,text", EXAMPLES.items())
def test_routed_in_all_languages(monkeypatch, language, text):
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "local")
    monkeypatch.setattr(intake, "structured", lambda *_: pytest.fail("Expected reviewed routes"))
    for lang in EXAMPLES:
        items = intake.classify(text, lang, {101, 102}, 102)
        assert [(i.type, i.team) for i in items] == [
            ("request", "Housekeeping"), ("complaint", "Maintenance"), ("note", "Housekeeping")]
        assert "× 2" in items[0].description
        for i in items:
            assert i.room_number == 102 and i.priority == "normal"
            intake.validate_text(i.title, i.description, lang)
            assert i._copies[lang]["title"] == i.title


@pytest.mark.parametrize("text", [
    "Do not bring towels.", "No extra towels please", "Water and pillows after dinner.",
    "Towels, but not today.", "Please bring 2 towels, not 3.", "Towels, towels.",
    "AC making noise. Something else too.", "Bring water ASAP", "Water or soap",
    "कल सफाई न करें", "タオルはいりません。", "Skip cleaning today unless I call.",
])
def test_unknown_modifier_requires_fresh_inference(text):
    assert not common.match_message(text, 102)


def test_deferred_delivery_and_language_switch(client, monkeypatch):
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "local")
    payload = {"text": "Can I have extra towels, and please skip cleaning today.",
               "room_number": 103, "language": "hi", "client_id": "butler-sample"}
    result = client.post("/api/messages?defer=true", json=payload).json()
    assert result["ai_processing_status"] == "processing"
    repeat = client.post("/api/messages?defer=true", json=payload).json()
    assert repeat["ai_processing_status"] == "processed" and repeat["id"] == result["id"]
    current = state(client)
    assert current["messages"][0]["original_message"] == payload["text"]
    tasks = [t for t in current["tasks"] if t["guest_request_id"] == result["id"]]
    assert sorted(t["type"] for t in tasks) == ["note", "request"]
    assert all(t["room_id"] == room(client, 103)["id"] and t["status"] == "pending" for t in tasks)
    assert all(set(t["translations"]) == set(EXAMPLES) for t in tasks)


def test_partial_multiroom_result_goes_to_review(monkeypatch):
    def partial(prompt, message, schema):
        return schema(needs_review=False, translated_message=message, items=[
            dict(room_number=101, type="request", team="Housekeeping", priority="normal",
                 title="Towels", description="Two towels")])
    monkeypatch.setattr(intake, "structured", partial)
    with pytest.raises(ValueError, match="coverage"):
        intake.classify("Room 101 needs two towels and 102 needs water.", "en", {101, 102})


def test_whole_message_fallback_and_cache_scope(monkeypatch):
    called = []
    text = "Extra towels. Please leave the parcel behind the desk."
    def classify(prompt, message, schema):
        assert text in message
        called.append(message)
        return schema(needs_review=False, translated_message=text, items=[
            dict(room_number=102, type="request", team="Housekeeping", priority="normal",
                 title="तौलिए", description="अतिरिक्त तौलिए"),
            dict(room_number=102, type="note", team="Front desk", priority="normal",
                 title="पार्सल", description="पार्सल डेस्क के पीछे छोड़ें")])
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "local")
    monkeypatch.setattr(intake, "structured", classify)
    intake.local_multilingual.cache_clear()
    for hotel in (1, 1, 2):
        assert len(intake.classify(text, "hi", {102}, 102, hotel_id=hotel)) == 2
    assert len(called) == 2
    with pytest.raises(ValueError):
        intake.classify(text, "hi", {101}, 102, hotel_id=1)
    intake.local_multilingual.cache_clear()

