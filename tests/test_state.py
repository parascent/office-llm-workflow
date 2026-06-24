# tests/test_state.py
import json
from pathlib import Path

from state import Run, create_run, load_run, STAGES


def test_create_run_makes_layout(tmp_path):
    run = create_run(root=tmp_path, slug="user-auth")
    assert run.dir.exists()
    assert (run.dir / "schema.sql").exists()
    assert (run.dir / "tests" / "approved").is_dir()
    assert (run.dir / "critique").is_dir()
    assert (run.dir / "generated").is_dir()
    assert (run.dir / "decisions.log").exists()
    # state.json initialised at first stage
    state = json.loads((run.dir / "state.json").read_text())
    assert state["stage"] == STAGES[0]


def test_advance_stage_persists(tmp_path):
    run = create_run(root=tmp_path, slug="x")
    run.advance()
    reloaded = load_run(run.dir)
    assert reloaded.stage == STAGES[1]


def test_record_decision_appends_log(tmp_path):
    run = create_run(root=tmp_path, slug="x")
    run.record_decision(kind="test", name="t1", decision="ACCEPTED")
    run.record_decision(kind="critique", name="idx_a", decision="REJECTED",
                        note="too broad")
    log = (run.dir / "decisions.log").read_text()
    assert "test" in log and "t1" in log and "ACCEPTED" in log
    assert "REJECTED" in log and "too broad" in log


def test_load_run_round_trips_state(tmp_path):
    run = create_run(root=tmp_path, slug="x")
    run.advance()
    run.advance()
    reloaded = load_run(run.dir)
    assert reloaded.stage == STAGES[2]
