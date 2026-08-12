# llm-dev-workflow

Runnable implementation of the **LLM in Development Workflow** methodology.
The human designs; the LLM proposes tests, critique, scaffolding, and
translation; **every LLM proposal passes a human approval gate** before it
affects the run.

The original methodology note is included verbatim at
[`docs/methodology.md`](docs/methodology.md) (source: Obsidian vault,
`ProgrammingTips/LLM in Development Workflow.md`).

## Status

- **Methodology:** [`docs/methodology.md`](docs/methodology.md) — the original "LLM in Development Workflow" note, verbatim.
- **Design:** [`docs/spec.md`](docs/spec.md) — approved.
- **Build plan:** [`docs/plans/2026-06-24-implementation.md`](docs/plans/2026-06-24-implementation.md) — 15 TDD tasks, all complete.
- **Operator's guide:** [`docs/getting-started.md`](docs/getting-started.md) — how to actually run a session.
- **Tests:** `python -m pytest` — 34 passing.

## Setup

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml      # then edit it
export LLM_API_KEY=YOUR_KEY             # name must match api_key_env in config.yaml
```

## Usage

```bash
# Part A — add a feature to an existing app
python cli.py feature --req requirements.md --schema schema.sql \
    --language python --framework fastapi --slug user-auth

# Part B — start a brand-new app
python cli.py newapp --doc design.md --dir ./newapp

# resume an interrupted run
python cli.py resume --run runs/2026-06-24-090000-user-auth
```

Global options `--config` (default `config.yaml`) and `--runs-dir` (default
`runs`) may appear before or after the subcommand.

## What the gates enforce

Every human-approval checkpoint funnels through one `gate()` function in
[`gates.py`](gates.py). That single chokepoint is what makes the workflow's
discipline structural rather than habitual.

| Gate | Required | Can skip? |
|------|----------|-----------|
| per-test approval | yes | yes (abandon the test) |
| critique recommendation | justification if rejected | yes |
| peer review of final schema | yes | **no** |
| translate artifact | yes | yes |
| doc-change (Part B) | yes | yes |
| doc/schema consistency (Part B) | yes | **no** |

At the prompt (`approve? [y/n/edit/skip]`):
- `y` — accept.
- `n` — **requires a one-line justification** (workflow step-5 rule).
- `edit` — opens `$EDITOR` on a temp copy; the edited result is what's used.
- `skip` — abandon the proposal (invalid for peer_review, which is mandatory).

Every decision is appended to `runs/<run>/decisions.log`, including the
justification you gave when rejecting a recommendation.

## The five agents

| Agent | Loop / step | Yields |
|-------|-------------|--------|
| `test_gen` | Part A step 2 | one SQL test at a time; refuses to proceed if an external API has no mock endpoint |
| `critique` | Part A step 4 | one schema recommendation at a time, against an architect-authored checklist |
| `translate` | Part A step 8 | models/controllers + migration SQL + rollback + API docs, one file at a time |
| `architect` | Part B step 2 | one targeted section change to the architecture doc |
| `scaffold` | Part B step 4 | one scaffolding file at a time from the finalized doc |

Agents are **dumb proposers**: they load a curated prompt, call the model, and
yield proposals. They never call `gate()` — only the orchestrator gates, so the
discipline stays in one place. Prompts live in [`prompts/`](prompts/) as plain
markdown; review them, edit them, the orchestrator reads them at runtime.

## Layout

```
cli.py            # feature / newapp / resume subcommands
orchestrator.py   # the two loops + stopping rules; calls agents + gate()
gates.py          # gate() — the single approval chokepoint
state.py          # per-run folder + state.json resume marker
db.py             # SQLite test substrate (execution engine, not storage)
config.py         # config.yaml loader
agents/           # base.py + the five agents
prompts/          # curated, editable markdown prompts
tests/            # pytest, one file per module
docs/             # methodology.md + spec.md + plans/
runs/             # per-run audit trails (gitignored)
```

## How the workflow preserves engineering skills

The human always makes design decisions first (SQL schema, architecture doc).
The LLM's role is to verify, critique, and execute against the human-authored
design — with explicit approval gates wherever the LLM could otherwise drift
into designing. See [`docs/spec.md`](docs/spec.md) for the full rationale and
[`docs/plans/2026-06-24-implementation.md`](docs/plans/2026-06-24-implementation.md)
for the task-by-task build.
