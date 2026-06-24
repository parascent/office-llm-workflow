# cli.py
"""argparse entrypoint: feature / newapp / resume subcommands.

Thin shell over orchestrator.run_feature / run_newapp. All it does is parse
args, load config, create (or load) a Run, and hand off to the loop.
"""
import argparse
import sys
from pathlib import Path

import orchestrator as orch
from config import load_config
from state import create_run, load_run

# Re-exported so tests can monkeypatch cli.create_run to control run placement.
create_run = create_run


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="LLM-Dev-Workflow")

    def add_global_opts(sub):
        """Let --config/--runs-dir appear either before OR after the
        subcommand, so both ``cli feature --config ...`` and
        ``cli --config ... feature`` work."""
        sub.add_argument("--config", default="config.yaml")
        sub.add_argument("--runs-dir", default="runs")

    sub = p.add_subparsers(dest="command", required=True)

    f = sub.add_parser("feature", help="Part A — add a feature to an existing app")
    f.add_argument("--req", required=True)
    f.add_argument("--schema", required=True,
                   help="inline SQL schema OR a .sql path")
    f.add_argument("--language", required=True)
    f.add_argument("--framework", required=True)
    f.add_argument("--slug", default="feature")
    add_global_opts(f)

    n = sub.add_parser("newapp", help="Part B — start a brand-new app")
    n.add_argument("--doc", required=True)
    n.add_argument("--dir", required=True, dest="app_dir")
    n.add_argument("--slug", default="newapp")
    add_global_opts(n)

    r = sub.add_parser("resume", help="resume an interrupted run")
    r.add_argument("--run", required=True)
    add_global_opts(r)
    return p


def _read_text(arg: str) -> str:
    """Treat the arg as a file path if it exists, else as literal text."""
    p = Path(arg)
    if p.exists():
        return p.read_text()
    return arg


def main(argv=None):
    args = build_parser().parse_args(argv)
    config = load_config(args.config)
    runs_root = Path(args.runs_dir)

    if args.command == "feature":
        run = create_run(root=runs_root, slug=args.slug)
        orch.run_feature(
            run,
            schema=_read_text(args.schema),
            requirements=_read_text(args.req),
            language=args.language,
            framework=args.framework,
            config=config,
            prompts_dir="prompts",
        )
    elif args.command == "newapp":
        run = create_run(root=runs_root, slug=args.slug)
        orch.run_newapp(
            run,
            doc=_read_text(args.doc),
            app_dir=args.app_dir,
            config=config,
            prompts_dir="prompts",
        )
    elif args.command == "resume":
        run = load_run(args.run)
        print(f"Resuming run at stage: {run.stage}")
        print("Re-run the command that started this run; state.json drives the loop.")


if __name__ == "__main__":
    main()
