# tests/test_test_gen.py
import agents.base as base
from agents.test_gen import TestGenAgent

PROMPTS = "prompts"
CFG = {"provider": "openai", "model": "gpt-4o", "base_url": None,
       "api_key_env": "LLM_API_KEY"}


def test_test_gen_yields_one_proposal_per_call(monkeypatch):
    # each call_model returns one JSON block; propose() loops, yielding one at a time
    outputs = iter([
        '```json\n{"name": "t1", "artifact": {"type": "should_equal", "query": "SELECT 1", "expected_value": 1}}\n```',
        '```json\n{"name": "DONE", "artifact": {}}\n```',
    ])
    monkeypatch.setattr(base, "call_model", lambda msgs, cfg: next(outputs))
    monkeypatch.setenv("LLM_API_KEY", "k")
    agent = TestGenAgent(PROMPTS, CFG)
    proposals = list(agent.propose({"schema": "CREATE TABLE t(a);",
                                    "requirements": "x", "mock_endpoints": []}))
    assert proposals[0].name == "t1"
    # DONE sentinel stops the loop
    assert len(proposals) == 1


def test_test_gen_flags_missing_mock_endpoint(monkeypatch):
    outputs = iter([
        '```json\n{"name": "BLOCKING", "missing_mock": "payments", "reason": "no mock"}\n```',
    ])
    monkeypatch.setattr(base, "call_model", lambda msgs, cfg: next(outputs))
    monkeypatch.setenv("LLM_API_KEY", "k")
    agent = TestGenAgent(PROMPTS, CFG)
    proposals = list(agent.propose({"schema": "x", "requirements": "charge a card",
                                    "mock_endpoints": []}))
    assert proposals and proposals[0].name == "BLOCKING"
