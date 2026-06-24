# tests/test_gates.py
import gates
from gates import gate, GateResult
from state import create_run


def make_run(tmp_path):
    return create_run(root=tmp_path, slug="t")


def test_accept_logs_decision(tmp_path, monkeypatch):
    monkeypatch.setattr(gates, "_prompt", lambda *a: ("y", ""))
    run = make_run(tmp_path)
    res = gate(run, kind="test", name="t1", proposal="SELECT 1;")
    assert res.decision == "ACCEPTED"
    assert "t1" in (run.dir / "decisions.log").read_text()


def test_reject_requires_justification(tmp_path, monkeypatch):
    monkeypatch.setattr(gates, "_prompt", lambda *a: ("n", "too broad"))
    run = make_run(tmp_path)
    res = gate(run, kind="critique", name="idx", proposal="add index")
    assert res.decision == "REJECTED"
    assert res.note == "too broad"
    assert "too broad" in (run.dir / "decisions.log").read_text()


def test_skip_allowed_for_tests(tmp_path, monkeypatch):
    monkeypatch.setattr(gates, "_prompt", lambda *a: ("skip", ""))
    run = make_run(tmp_path)
    res = gate(run, kind="test", name="t1", proposal="SELECT 1;")
    assert res.decision == "SKIPPED"


def test_peer_review_cannot_be_skipped(tmp_path, monkeypatch):
    # first input is 'skip' (invalid for peer_review), then 'y'
    answers = iter([("skip", ""), ("y", "")])
    monkeypatch.setattr(gates, "_prompt", lambda *a: next(answers))
    run = make_run(tmp_path)
    res = gate(run, kind="peer_review", name="schema", proposal="schema.sql")
    assert res.decision == "ACCEPTED"


def test_edit_returns_edited_text(tmp_path, monkeypatch):
    monkeypatch.setattr(gates, "_prompt", lambda *a: ("edit", "EDITED BODY"))
    monkeypatch.setattr(gates, "_open_editor", lambda initial: "EDITED BODY")
    run = make_run(tmp_path)
    res = gate(run, kind="scaffold_chunk", name="main.py",
               proposal="ORIGINAL")
    assert res.decision == "EDITED"
    assert res.edited == "EDITED BODY"
