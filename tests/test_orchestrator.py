# tests/test_orchestrator.py
import orchestrator as orch
import gates as gates_mod
import agents.base as base

CFG = {"provider": "openai", "model": "gpt-4o", "base_url": None,
       "api_key_env": "LLM_API_KEY", "mock_endpoints": []}
PROMPTS = "prompts"


def test_feature_loop_runs_and_translates(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "k")
    # schema is provided by the human (we just write it)
    schema = "CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT NOT NULL);"

    # test_gen -> one passing test -> DONE
    test_outputs = iter([
        '```json\n{"name": "empty", "artifact": {"type": "should_equal", "query": "SELECT count(*) FROM users;", "expected_value": 0}}\n```',
        '```json\n{"name": "DONE", "artifact": {}}\n```',
    ])
    # critique -> DONE immediately (no changes => loop stops)
    critique_outputs = iter(['```json\n{"name": "DONE"}\n```'])
    # translate -> one file -> DONE
    translate_outputs = iter([
        '```json\n{"name": "models/user.py", "content": "class User: pass"}\n```',
        '```json\n{"name": "DONE"}\n```',
    ])

    def fake_call(msgs, cfg):
        # distinguish by the system content
        joined = " ".join(m["content"] for m in msgs if m["role"] == "user")
        if "FIRST test" in joined or "NEXT test" in joined:
            return next(test_outputs)
        if "FIRST recommendation" in joined or "NEXT recommendation" in joined:
            return next(critique_outputs)
        if "FIRST artifact" in joined or "NEXT artifact" in joined:
            return next(translate_outputs)
        raise AssertionError("unexpected call_model")

    monkeypatch.setattr(base, "call_model", fake_call)
    # auto-approve every gate
    monkeypatch.setattr(gates_mod, "_prompt", lambda *a: ("y", ""))

    run = orch.create_run(root=tmp_path, slug="user-auth")
    (run.dir / "schema.sql").write_text(schema)

    orch.run_feature(run, schema=schema, requirements="store users with email",
                     language="python", framework="fastapi",
                     config=CFG, prompts_dir=PROMPTS)

    # translate output written to generated/
    gen = (run.dir / "generated" / "models_user.py").read_text()
    assert "class User" in gen
