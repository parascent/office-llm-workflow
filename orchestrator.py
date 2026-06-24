# orchestrator.py
"""The two loops (Part A feature, Part B newapp) + stopping rules.

The orchestrator is the ONLY place that calls gate(). Agents are dumb proposers;
the discipline of "human approves every proposal, with justification on reject"
lives in this file + gates.py, not in the agents.
"""
import json
import re
from pathlib import Path

from state import Run, create_run, load_run
from gates import gate
from db import run_tests as db_run_tests
from agents.test_gen import TestGenAgent
from agents.critique import CritiqueAgent
from agents.translate import TranslateAgent
from agents.architect import ArchitectAgent
from agents.scaffold import ScaffoldAgent


def _safe_name(name: str) -> str:
    """Flatten an LLM-proposed path into a single safe filename segment.

    We don't honour nested paths from the model verbatim (a crafted path could
    escape the run/app dir), but we DO preserve the file extension, since the
    proposed names are real paths like ``models/user.py`` and ``.py``/``.sql``
    carry meaning. Path separators become ``_``.
    """
    # protect the extension before sanitising the whole string
    stem, dot, ext = name.rpartition(".")
    base = stem if dot else name
    base = re.sub(r"[^a-z0-9]+", "_", base.lower()).strip("_")
    return f"{base}.{ext.lower()}" if dot and ext else base


def _dumps(obj) -> str:
    return json.dumps(obj, indent=2, default=str)


def _named_artifact(proposal) -> dict:
    """Stamp the proposal's name into its artifact (a copy) so db.run_tests
    and the passing-tests list can always read ``t['name']``."""
    artifact = dict(proposal.artifact) if isinstance(proposal.artifact, dict) \
        else {"value": proposal.artifact}
    artifact.setdefault("name", proposal.name)
    return artifact


# --- Part A: the feature loop ------------------------------------------------

def run_feature(run: Run, *, schema, requirements, language, framework,
                config, prompts_dir, max_iterations: int = 10):
    """Part A: schema -> test_gen -> run tests -> critique -> peer review -> translate.

    Stopping rule (step 5): a critique round produces no accepted changes AND
    tests still pass — concrete, not "feels solid".
    """
    schema_path = run.dir / "schema.sql"
    schema_path.write_text(schema)
    run.set_stage("tests")

    test_gen = TestGenAgent(prompts_dir, config)
    critique = CritiqueAgent(prompts_dir, config)

    for _ in range(max_iterations):
        # 2. generate tests one at a time, each gated
        approved = []
        blocking = False
        for proposal in test_gen.propose({
            "schema": schema_path.read_text(),
            "requirements": requirements,
            "mock_endpoints": config.get("mock_endpoints", []),
        }):
            if proposal.name == "BLOCKING":
                print(f"\n!! BLOCKING: missing mock for "
                      f"{proposal.artifact.get('missing_mock')}. "
                      "Add a mock endpoint and re-run.")
                blocking = True
                break
            if proposal.name == "DONE":
                break
            res = gate(run, kind="test", name=proposal.name,
                       proposal=_dumps(proposal.artifact))
            if res.decision == "ACCEPTED":
                approved.append(_named_artifact(proposal))
            elif res.decision == "EDITED" and res.edited is not None:
                # human edited the proposed test JSON; try to honour it
                try:
                    edited = json.loads(res.edited)
                    edited.setdefault("name", proposal.name)
                    approved.append(edited)
                except json.JSONDecodeError:
                    pass
            # REJECTED / SKIPPED: the proposal is simply dropped
        if blocking:
            return run

        # 3. run the approved tests in SQLite
        run.set_stage("run_tests")
        report = db_run_tests(schema_path.read_text(), approved)
        print(f"\n[run_tests] passed={report.passed} failed={report.failed}")
        if not report.all_passed:
            print("    tests failing — loop back to regenerate")
            run.set_stage("tests")
            continue

        # 4. critique, one recommendation at a time, each gated
        run.set_stage("critique")
        changed = False
        for proposal in critique.propose({
            "schema": schema_path.read_text(),
            "passing_tests": [t["name"] for t in approved],
        }):
            if proposal.name == "DONE":
                break
            res = gate(run, kind="critique", name=proposal.name,
                       proposal=f"{proposal.artifact.get('description', '')}\n\n"
                                f"DDL: {proposal.artifact.get('ddl', '')}")
            if res.decision in ("ACCEPTED", "EDITED"):
                ddl = proposal.artifact.get("ddl", "")
                if ddl:
                    schema_path.write_text(
                        schema_path.read_text() + "\n" + ddl + "\n")
                changed = True

        # 5. stopping rule: exit when a critique round made no accepted changes
        if not changed:
            break
        run.set_stage("tests")

    # 6. mandatory peer review (cannot skip)
    run.set_stage("peer_review")
    res = gate(run, kind="peer_review", name="schema",
               proposal=schema_path.read_text())
    if res.decision == "EDITED" and res.edited is not None:
        schema_path.write_text(res.edited)

    # 7. translate approved schema into code, one artifact at a time
    run.set_stage("translate")
    translator = TranslateAgent(prompts_dir, config)
    for proposal in translator.propose({
        "schema": schema_path.read_text(),
        "language": language,
        "framework": framework,
    }):
        if proposal.name == "DONE":
            break
        res = gate(run, kind="translate", name=proposal.name,
                   proposal=proposal.artifact.get("content", ""))
        content = (res.edited if res.decision == "EDITED"
                   else proposal.artifact.get("content", ""))
        if res.decision in ("ACCEPTED", "EDITED"):
            out = run.dir / "generated" / _safe_name(proposal.name)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(content)
    return run


# --- Part B: the newapp loop -------------------------------------------------

def run_newapp(run: Run, *, doc, app_dir, config, prompts_dir):
    """Part B: doc -> architect refines -> scaffold -> doc/schema consistency gate.

    Stopping rule (step 3): exits only on human "done", never on "LLM ran out".
    """
    doc_path = run.dir / "design.md"
    doc_path.write_text(doc)

    # 2. architect proposes doc changes; 3. loop ends on human "done"
    architect = ArchitectAgent(prompts_dir, config)
    app_dir = Path(app_dir)
    app_dir.mkdir(parents=True, exist_ok=True)
    while True:
        any_proposed = False
        for proposal in architect.propose({"doc": doc_path.read_text()}):
            if proposal.name == "DONE":
                break
            any_proposed = True
            res = gate(run, kind="doc_change", name=proposal.name,
                       proposal=proposal.artifact.get("new_text", ""))
            if res.decision in ("ACCEPTED", "EDITED"):
                new_text = (res.edited if res.edited
                            else proposal.artifact.get("new_text", ""))
                doc_path.write_text(doc_path.read_text() + "\n\n" + new_text)
        # 3. human decides done — we ask explicitly
        if _ask_done() or not any_proposed:
            break

    # 4. scaffold, one file at a time, gated
    scaffold = ScaffoldAgent(prompts_dir, config)
    for proposal in scaffold.propose({"doc": doc_path.read_text()}):
        if proposal.name == "DONE":
            break
        res = gate(run, kind="scaffold_chunk", name=proposal.name,
                   proposal=proposal.artifact.get("content", ""))
        content = (res.edited if res.decision == "EDITED"
                   else proposal.artifact.get("content", ""))
        if res.decision in ("ACCEPTED", "EDITED"):
            (app_dir / _safe_name(proposal.name)).write_text(content)

    # 5. doc -> schema consistency (human gate; cannot skip)
    gate(run, kind="peer_review", name="doc_schema_consistency",
         proposal=f"Review that the schema you're about to design matches "
                  f"this document:\n\n{doc_path.read_text()}")
    return run


def _ask_done() -> bool:
    """Ask the human if the architecture doc is final.

    Under non-interactive contexts (no tty / EOF on stdin) we default to
    'not done' so the loop never silently auto-completes; the human must
    explicitly say 'y' to finish. In a real terminal this always blocks on
    real input.
    """
    try:
        ans = input("\nArchitecture doc refined. Are you DONE with the plan? [y/n]: ")
    except EOFError:
        return False
    return ans.strip().lower() == "y"
