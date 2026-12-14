"""Check validation and failure handling on the hosted provider without spending quota."""
import json

import httpx
import openai
import pytest

from .test_workflows import client, state
from backend import intake


@pytest.fixture
def workers_ai(monkeypatch):
    monkeypatch.setenv("BUTLER_AI_PROVIDER", "workers_ai")
    monkeypatch.setenv("BUTLER_CLOUDFLARE_ACCOUNT_ID", "b" * 32)
    monkeypatch.setenv("BUTLER_CLOUDFLARE_API_TOKEN", "mock-test-token")
    requests = []

    def patch_provider(response):
        def send(req):
            requests.append(req)
            return response
        def provider(**kwargs):
            return openai.OpenAI(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(send)))
        monkeypatch.setattr(intake, "OpenAI", provider)

    return requests, patch_provider


@pytest.mark.parametrize("lang,title", [
    ("en", "Leaking tap"), ("hi", "टपकता नल"), ("ta", "குழாய் கசிவு"),
    ("te", "కుళాయి లీక్"), ("bn", "কলের ফুটো"), ("kn", "ನಲ್ಲಿ ಸೋರಿಕೆ"),
    ("ml", "ടാപ്പ് ചോർച്ച"), ("ja", "蛇口から水漏れ"),
])
def test_workers_ai_structured_task_in_each_language(client, workers_ai, lang, title):
    requests, patch_provider = workers_ai
    item = {"room_number":102, "type":"complaint", "title":title, "description":title,
            "priority":"normal", "team":"Maintenance"}
    response = {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps({
        "translated_message": title, "needs_review": False, "items": [item],
    }, ensure_ascii=False)}}]}
    patch_provider(httpx.Response(200, json=response))
    original = "The washbasin tap drips after closing it firmly."
    saved = client.post("/api/messages", json={"text":original, "language":lang, "room_number":102,
                                               "client_id":"hosted-provider-test"}).json()
    assert saved["ai_processing_status"] == "processed" and saved["original_message"] == original
    task, = [task for task in state(client)["tasks"] if task["guest_request_id"] == saved["id"]]
    assert task["translations"][lang]["title"] == title
    assert task["status"] == "pending" and task["assigned_to"] == "Maintenance"
    sent, = requests
    assert sent.url.host == "api.cloudflare.com"
    assert sent.url.path.endswith("/ai/v1/chat/completions")
    body = json.loads(sent.content)
    assert body["model"] == intake.WORKERS_AI_MODEL
    assert body["response_format"]["type"] == "json_schema"
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert "Set translated_message to an empty string" in body["messages"][0]["content"]
    assert body["store"] is False


def test_workers_ai_quota_goes_to_manual_review(client, workers_ai):
    requests, patch_provider = workers_ai
    patch_provider(httpx.Response(429, json={"errors": [{"message": "Daily free allocation reached"}]}))
    original = "Would someone check the west corridor door? The handle jams."
    saved = client.post("/api/messages", json={"text":original, "language":"en", "room_number":102,
                                               "client_id":"hosted-quota-test"}).json()
    assert saved["ai_processing_status"] == "review"
    assert saved["original_message"] == original
    assert not any(t["guest_request_id"] == saved["id"] for t in state(client)["tasks"])
    assert len(requests) == 1
