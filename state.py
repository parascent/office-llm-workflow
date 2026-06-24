# state.py
import json
import re
from datetime import datetime, timezone
from pathlib import Path

STAGES = [
    "schema", "tests", "run_tests", "critique", "peer_review", "translate",
]


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "run"


class Run:
    """A per-run folder: the source of truth for resume + audit trail.

    State lives in files (state.json, decisions.log), never in memory, so any
    run is resumable from disk alone.
    """

    def __init__(self, dir: Path):
        self.dir = Path(dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.dir / "state.json"
        self.state = self._load_state()

    def _load_state(self) -> dict:
        if self.state_path.exists():
            return json.loads(self.state_path.read_text())
        return {"stage": STAGES[0], "approved_tests": 0, "critique_rounds": 0}

    def _save(self):
        self.state_path.write_text(json.dumps(self.state, indent=2))

    @property
    def stage(self) -> str:
        return self.state["stage"]

    def advance(self):
        i = STAGES.index(self.state["stage"])
        if i < len(STAGES) - 1:
            self.state["stage"] = STAGES[i + 1]
            self._save()

    def set_stage(self, stage: str):
        if stage not in STAGES:
            raise ValueError(f"unknown stage {stage!r}")
        self.state["stage"] = stage
        self._save()

    def record_decision(self, *, kind: str, name: str, decision: str, note: str = ""):
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        line = f"{ts} | {kind} | {name} | {decision}"
        if note:
            line += f' | "{note}"'
        with open(self.dir / "decisions.log", "a") as f:
            f.write(line + "\n")
        if decision == "ACCEPTED" and kind == "test":
            self.state["approved_tests"] += 1
            self._save()
        if kind == "critique":
            self.state["critique_rounds"] += 1
            self._save()


def create_run(*, root: Path, slug: str) -> Run:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M%S")
    run_dir = root / f"{ts}-{_slugify(slug)}"
    run_dir.mkdir()
    (run_dir / "schema.sql").touch()
    (run_dir / "tests" / "approved").mkdir(parents=True)
    (run_dir / "critique").mkdir(parents=True)
    (run_dir / "generated").mkdir(parents=True)
    (run_dir / "decisions.log").touch()
    run = Run(run_dir)
    run._save()
    return run


def load_run(run_dir: Path) -> Run:
    return Run(run_dir)
