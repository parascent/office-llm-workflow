# tests/test_critique.py
import agents.base as base
from agents.critique import CritiqueAgent

PROMPTS = "prompts"
CFG = {"provider": "openai", "model": "gpt-4o", "base_url": None,
       "api_key_env": "LLM_API_KEY"}


def test_critique_yields_recommendations_until_done(monkeypatch):
    outputs = iter([
        '```json\n{"name": "idx_email", "description": "add index", "ddl": "CREATE INDEX...", "severity": "medium"}\n```',
        '```json\n{"name": "DONE"}\n```',
    ])
    monkeypatch.setattr(base, "call_model", lambda msgs, cfg: next(outputs))
    monkeypatch.setenv("LLM_API_KEY", "k")
    agent = CritiqueAgent(PROMPTS, CFG)
    recs = list(agent.propose({"schema": "CREATE TABLE users(id);",
                               "passing_tests": []}))
    assert recs[0].name == "idx_email"
    assert len(recs) == 1
