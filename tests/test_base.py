# tests/test_base.py
import pytest

import agents.base as base
from agents.base import call_model


class CapturingHttp:
    def __init__(self, resp_payload, status=200):
        self.resp = resp_payload
        self.status = status
        self.calls = []

    def post(self, url, headers=None, json=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "json": json})
        return _Resp(self.resp, self.status)


class _Resp:
    def __init__(self, payload, status):
        self._payload = payload
        self.status_code = status

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


CONFIG = {"provider": "openai", "model": "gpt-4o", "base_url": None,
          "api_key_env": "LLM_API_KEY"}


def test_call_model_openai_compatible(monkeypatch):
    http = CapturingHttp({"choices": [{"message": {"content": "HELLO"}}]})
    monkeypatch.setattr(base, "_http", http)
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    out = call_model([{"role": "user", "content": "hi"}], CONFIG)
    assert out == "HELLO"
    assert http.calls[0]["headers"]["Authorization"] == "Bearer sk-test"
    assert http.calls[0]["json"]["model"] == "gpt-4o"


def test_call_model_anthropic(monkeypatch):
    http = CapturingHttp({"content": [{"type": "text", "text": "YO"}]})
    monkeypatch.setattr(base, "_http", http)
    monkeypatch.setenv("LLM_API_KEY", "ant-test")
    cfg = {**CONFIG, "provider": "anthropic", "model": "claude"}
    out = call_model([{"role": "user", "content": "hi"}], cfg)
    assert out == "YO"
    assert http.calls[0]["headers"]["x-api-key"] == "ant-test"


def test_call_model_retries_transient_then_fails(monkeypatch):
    http = CapturingHttp({}, status=500)
    monkeypatch.setattr(base, "_http", http)
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setattr(base.time, "sleep", lambda *_: None)
    with pytest.raises(RuntimeError):
        call_model([{"role": "user", "content": "hi"}], CONFIG)
    assert len(http.calls) == 3   # bounded retry


def test_call_model_uses_base_url(monkeypatch):
    http = CapturingHttp({"choices": [{"message": {"content": "X"}}]})
    monkeypatch.setattr(base, "_http", http)
    monkeypatch.setenv("LLM_API_KEY", "k")
    cfg = {**CONFIG, "base_url": "https://gateway.internal"}
    call_model([{"role": "user", "content": "hi"}], cfg)
    assert http.calls[0]["url"].startswith("https://gateway.internal")


def test_parse_json_block_extracts_fenced_json():
    raw = 'Here you go:\n```json\n{"name": "t", "type": "should_equal"}\n```\n'
    obj = base.parse_json_block(raw)
    assert obj == {"name": "t", "type": "should_equal"}


def test_parse_json_block_extracts_bare_json():
    raw = 'noise {"a": 1} trailing'
    assert base.parse_json_block(raw) == {"a": 1}


def test_proposal_from_llm_output_yields_proposals():
    raw = (
        '```json\n{"name": "t1", "artifact": {"type": "should_equal"}}\n```\n'
        '```json\n{"name": "t2", "artifact": {"type": "should_error"}}\n```'
    )
    proposals = list(base.proposals_from_text(raw))
    assert [p.name for p in proposals] == ["t1", "t2"]
