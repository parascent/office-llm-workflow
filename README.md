# llm-dev-workflow

Runnable implementation of the **LLM in Development Workflow** methodology — the human designs, the LLM proposes tests / critique / scaffolding / translation, and every LLM proposal passes a human approval gate before it affects the run.

The methodology lives in the Obsidian vault at `ProgrammingTips/LLM in Development Workflow.md`.

## Status

- **Design:** [`docs/spec.md`](docs/spec.md) — approved.
- **Build plan:** [`docs/plans/2026-06-24-implementation.md`](docs/plans/2026-06-24-implementation.md) — 15 TDD tasks.
- **Code:** not yet implemented. Run the plan to build it.

## Layout (target, per the plan)

```
orchestrator.py        # the two loops + gate calls
gates.py               # gate() — the single approval chokepoint
cli.py                 # feature / newapp / resume subcommands
state.py               # per-run folder + state.json resume
db.py                  # SQLite test substrate
config.py              # config.yaml loader
agents/                # test_gen, critique, translate, architect, scaffold
prompts/               # curated, editable markdown prompts
docs/                  # spec + plan
tests/                 # pytest, one per module
```

## How the workflow preserves engineering skills

The human always makes design decisions first (SQL schema, architecture doc). The LLM's role is to verify, critique, and execute against the human-authored design — with explicit approval gates wherever the LLM could otherwise drift into designing.

See the spec for the full rationale.
