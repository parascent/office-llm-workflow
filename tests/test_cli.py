# tests/test_cli.py
import sys
import cli
import orchestrator as orch


def test_feature_subcommand_invokes_run_feature(tmp_path, monkeypatch):
    called = {}

    def fake_run_feature(run, **kw):
        called["run"] = run
        called["kw"] = kw
        return run

    monkeypatch.setattr(orch, "run_feature", fake_run_feature)
    # cli.create_run is a re-export of state.create_run; patch it on the cli
    # module so we control where the run folder lands.
    monkeypatch.setattr(cli, "create_run",
                        lambda root, slug: orch.create_run(root=root, slug=slug))

    req = tmp_path / "req.md"
    req.write_text("do a thing")
    cfg = tmp_path / "config.yaml"
    cfg.write_text("provider: openai\nmodel: gpt-4o\nbase_url: null\n"
                   "api_key_env: LLM_API_KEY\nmock_endpoints: []\n")

    monkeypatch.setattr(sys, "argv", [
        "cli.py", "feature", "--req", str(req), "--config", str(cfg),
        "--runs-dir", str(tmp_path / "runs"), "--slug", "feat",
        "--language", "python", "--framework", "fastapi",
        "--schema", "CREATE TABLE t(a);",
    ])
    monkeypatch.setenv("LLM_API_KEY", "k")
    cli.main()

    assert called["kw"]["requirements"] == "do a thing"
    assert called["kw"]["language"] == "python"
