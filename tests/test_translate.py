# tests/test_translate.py
import agents.base as base
from agents.translate import TranslateAgent

PROMPTS = "prompts"
CFG = {"provider": "openai", "model": "gpt-4o", "base_url": None,
       "api_key_env": "LLM_API_KEY"}


def test_translate_yields_files_then_done(monkeypatch):
    outputs = iter([
        '```json\n{"name": "models/user.py", "content": "class User: ..."}\n```',
        '```json\n{"name": "migrations/001_up.sql", "content": "CREATE TABLE..."}\n```',
        '```json\n{"name": "DONE"}\n```',
    ])
    monkeypatch.setattr(base, "call_model", lambda msgs, cfg: next(outputs))
    monkeypatch.setenv("LLM_API_KEY", "k")
    agent = TranslateAgent(PROMPTS, CFG)
    files = list(agent.propose({"schema": "CREATE TABLE users(id);",
                                "language": "python", "framework": "fastapi"}))
    assert [f.name for f in files] == ["models/user.py", "migrations/001_up.sql"]
