# gates.py
"""The single approval chokepoint.

Every human-approval checkpoint in both loops funnels through ``gate()``.
This is what makes the workflow's discipline structural rather than habitual:
the LLM proposes, the human approves each thing, with justification on reject.
"""
import os
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Optional

from state import Run

VALID_KINDS = {"test", "critique", "scaffold_chunk", "doc_change",
               "translate", "peer_review"}


@dataclass
class GateResult:
    decision: str            # ACCEPTED | REJECTED | SKIPPED | EDITED
    note: str = ""
    edited: Optional[str] = None


def _prompt(label: str) -> tuple[str, str]:
    """Return (choice, note/edited_text). Monkeypatched in tests."""
    raw = input(label).strip().lower()
    if raw == "n":
        note = input("    one-line justification: ").strip()
        return ("n", note)
    if raw == "edit":
        return ("edit", "")
    if raw == "skip":
        return ("skip", "")
    return ("y", "")


def _open_editor(initial: str) -> str:
    """Open $EDITOR on a temp copy of the proposal; return the saved text."""
    editor = os.environ.get("EDITOR", "vi")
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as f:
        f.write(initial)
        path = f.name
    subprocess.run([editor, path], check=True)
    with open(path) as f:
        return f.read()


def gate(run: Run, *, kind: str, name: str, proposal: str) -> GateResult:
    if kind not in VALID_KINDS:
        raise ValueError(f"unknown gate kind {kind!r}")

    print(f"\n[{kind}] {name}")
    print("-" * 60)
    print(proposal)
    print("-" * 60)

    can_skip = kind != "peer_review"
    while True:
        choice, note = _prompt(
            f"approve? [y/n/edit/{('skip' if can_skip else '')}]: ".strip() + " "
        )
        if choice == "skip" and not can_skip:
            print("    peer_review is mandatory — cannot skip.")
            continue
        break

    edited = None
    if choice == "y":
        decision = "ACCEPTED"
    elif choice == "n":
        decision = "REJECTED"
    elif choice == "skip":
        decision = "SKIPPED"
    elif choice == "edit":
        edited = _open_editor(proposal)
        decision = "EDITED"

    log_note = note
    if decision == "EDITED" and edited is not None:
        log_note = "edited" if not note else f"{note} | (edited)"
    run.record_decision(kind=kind, name=name, decision=decision, note=log_note)
    return GateResult(decision=decision, note=note, edited=edited)
