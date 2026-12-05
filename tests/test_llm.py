import json
from dataclasses import replace
import urllib.error
from voxguard import llm
from voxguard.config import settings


class FakeResponse:
    def __init__(self, content):
        self.content = content
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, _limit):
        return self.content


def test_configured_llm_json_is_parsed_and_sensitive_text_is_redacted(monkeypatch):
    monkeypatch.setattr(llm, "settings", replace(settings, llm_api_key="test-key", llm_base_url="https://provider.invalid/v1"))
    raw = {"choices": [{"message": {"content": json.dumps({"findings": [{"policy_id": 1, "evidence": "I guarantee profit", "confidence": 0.9}]})}}]}
    def fake_urlopen(request, timeout):
        sent = json.loads(request.data)
        assert timeout > 0
        assert "person@example.com" not in sent["messages"][1]["content"]
        assert "[REDACTED]" in sent["messages"][1]["content"]
        return FakeResponse(json.dumps(raw).encode())
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    policy = {"id": 1, "name": "Guarantee", "description": "No guaranteed profit", "enabled": True}
    result = llm.evaluate("Contact person@example.com. I guarantee profit", [policy])
    assert result[0]["evidence"] == "I guarantee profit"


def test_malformed_provider_output_abstains(monkeypatch):
    monkeypatch.setattr(llm, "settings", replace(settings, llm_api_key="test-key"))
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *_args, **_kwargs: FakeResponse(b"not-json"))
    assert llm.evaluate("Some words", []) == []


def test_provider_timeout_abstains_without_exposing_error(monkeypatch):
    monkeypatch.setattr(llm, "settings", replace(settings, llm_api_key="test-key"))
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *_args, **_kwargs: (_ for _ in ()).throw(urllib.error.URLError("timeout")))
    assert llm.evaluate("Some words", []) == []
