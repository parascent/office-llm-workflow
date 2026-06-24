# tests/test_part_b_agents.py
import agents.base as base
from agents.architect import ArchitectAgent
from agents.scaffold import ScaffoldAgent

PROMPTS = "prompts"
CFG = {"provider": "openai", "model": "gpt-4o", "base_url": None,
       "api_key_env": "LLM_API_KEY"}


def test_architect_yields_changes_then_done(monkeypatch):
    outputs = iter([
        '```json\n{"name": "add_retry_policy", "target_section": "error_handling", "new_text": "..."}\n```',
        '```json\n{"name": "DONE"}\n```',
    ])
    monkeypatch.setattr(base, "call_model", lambda msgs, cfg: next(outputs))
    monkeypatch.setenv("LLM_API_KEY", "k")
    agent = ArchitectAgent(PROMPTS, CFG)
    changes = list(agent.propose({"doc": "## scaffolding\n..."}))
    assert changes[0].name == "add_retry_policy"
    assert len(changes) == 1


def test_scaffold_yields_files_then_done(monkeypatch):
    outputs = iter([
        '```json\n{"name": "app/main.py", "content": "print(1)"}\n```',
        '```json\n{"name": "DONE"}\n```',
    ])
    monkeypatch.setattr(base, "call_model", lambda msgs, cfg: next(outputs))
    monkeypatch.setenv("LLM_API_KEY", "k")
    agent = ScaffoldAgent(PROMPTS, CFG)
    files = list(agent.propose({"doc": "## scaffolding\n..."}))
    assert files[0].name == "app/main.py"
