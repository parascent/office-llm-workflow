# LLM-Dev-Workflow — Design Spec

> A runnable agent that implements the [[LLM in Development Workflow]] methodology: the human designs, the LLM proposes/tests/critiques/implements, and **human approval gates** enforce the division of labor.

- **Date:** 2026-06-24
- **Status:** Approved (brainstormed with user)
- **Form:** Python orchestrator + pluggable agents (Approach 1)
- **Location:** `Projects/LLM-Dev-Workflow/` (inside the Obsidian vault)

---

## 1. Goal

Build a tool that operationalizes the LLM-in-development workflow for a corporate team, such that:

- The human always makes design decisions first (schema, architecture doc).
- The LLM's role is to **propose** (tests, critique, scaffolding, translation) — never to silently own design.
- Every LLM proposal passes through a **mandatory human approval gate** before it affects the run.
- The skill-preserving discipline (rejection justifications, peer review, per-test approval) is **structural**, enforced by the tool, not left to developer habit.

Non-goals (v1): web UI, multi-user/server mode, automatic git/PR operations, cost dashboards. Single developer, terminal, per-run files.

## 2. Chosen approach

**Approach 1 — Orchestrator + pluggable agents, shared gate function.**

One `orchestrator.py` drives both loops. Each agent is a module with a common interface, loading a curated prompt. **All approval gates funnel through one shared `gate()` function**, so the discipline can't be bypassed or implemented inconsistently. Resume is handled cheaply via per-run `state.json` rather than a full state-machine abstraction.

Decisions locked during brainstorming:

| Decision | Choice |
|----------|--------|
| Form factor | Python orchestrator (not prompt-only, not framework-locked) |
| LLM provider | OpenAI-compatible + Anthropic (provider-agnostic via `base_url`) |
| Approval UX | Interactive CLI prompts `[y/n/edit/skip]` |
| Persistence | Per-run folder of files (audit trail) + SQLite as **test substrate only** |
| v1 scope | Full Part A + Part B |

## 3. Project layout

Lives inside the vault under `Projects/`. `runs/` and `config.yaml` are gitignored so audit trails and secrets don't enter vault backup commits; the tool source stays tracked.

```
Projects/LLM-Dev-Workflow/
  orchestrator.py          # loop driver — calls agents + gate()
  gates.py                 # gate() — the single approval chokepoint
  cli.py                   # argparse: feature / newapp / resume
  state.py                 # per-run folder + state.json resume marker
  db.py                    # SQLite test substrate (build DB, load schema, run tests)
  agents/
    __init__.py
    base.py                # Agent protocol + call_model() (openai-compat + anthropic)
    test_gen.py            # Part A step 2
    critique.py            # Part A step 4 (loads architect-authored prompt)
    scaffold.py            # Part B step 4
    translate.py           # Part A step 8
    architect.py           # Part B step 2 (doc refinement)
  prompts/                 # curated, reviewable markdown
    test_gen.md
    critique.md            # architect-maintained checklist (THE prompt)
    scaffold.md
    translate.md
    architect.md           # doc-refinement checklist
  config.example.yaml      # provider/model/keys — copied to config.yaml
  requirements.txt         # requests, pyyaml
  .gitignore               # config.yaml, runs/, *.db
  README.md
  runs/                    # per-run audit trails (gitignored)
  docs/
    spec.md                # this file
```

### Usage

```bash
# Part A — add a feature to an existing app
python orchestrator.py feature --req requirements.md --app ./myapp

# Part B — start a brand-new app
python orchestrator.py newapp --doc design.md --dir ./newapp

# resume an interrupted run
python orchestrator.py resume --run runs/2026-06-24-user-auth
```

### Vault integration

The methodology note (`ProgrammingTips/LLM in Development Workflow.md`) carries a wiki-link `[[LLM-Dev-Workflow]]` pointing at the project README, so the spec and the runnable tool stay connected in the graph.

## 4. The `gate()` function

Every human-approval checkpoint funnels through **one function** in `gates.py`. This is what makes the workflow's discipline structural.

```python
def gate(kind, proposal, run_dir) -> GateResult:
    """
    kind:     "test" | "critique" | "scaffold_chunk" | "doc_change" | "translate" | "peer_review"
    proposal: the LLM's proposed artifact (test code, recommendation, file, ...)
    run_dir:  the per-run folder (for logging the decision)
    """
```

**Behavior at every gate:**

1. Print the proposal clearly (test name + code, recommendation text, or diff).
2. Prompt: `approve? [y/n/edit/skip]`
   - `y` → accept, append to run artifacts, log to `decisions.log`.
   - `n` → **require a one-line justification** (workflow step-5 rule), log it.
   - `edit` → open `$EDITOR` on a temp copy of the proposal; on save, treat as approved-with-edits, log the diff.
   - `skip` → abandon this proposal (only valid for tests/recommendations; **not** valid for the `peer_review` gate, which is mandatory).
3. Append a structured line to `decisions.log`:

```
2026-06-24T14:03:11 | test | should_reject_null_email | ACCEPTED
2026-06-24T14:04:02 | critique | add unique idx (user_id,email) | REJECTED | "too broad for our access pattern"
```

**Why one function:** the workflow's entire value is "the LLM proposes, the human approves each thing, with justification on rejection." A single chokepoint is the only way to guarantee uniform discipline across four agents and two loops. The `kind` argument lets `gate()` enforce per-kind rules (peer-review can't be skipped) without duplicating logic.

## 5. Agents and loops

### Shared interface (`agents/base.py`)

```python
class Agent:
    prompt_file: str
    def build_messages(self, context) -> list[dict]: ...
    def propose(self, context) -> Iterator[Proposal]: ...   # yields one at a time
```

Agents are **dumb proposers**: they load their curated prompt, call `call_model()`, and yield proposals one at a time. They never call `gate()` — only the orchestrator gates. This separation keeps the discipline in one place.

`call_model()` switches on `config["provider"]` (`openai` / `anthropic` / `openrouter`), reads keys from env vars, supports `base_url` for corporate gateways/Azure, and streams where supported.

### The four agents

| Agent | Loop / step | Input | Yields |
|-------|-------------|-------|--------|
| **test_gen** | Part A step 2 | schema + requirements (+ mock-endpoint list) | one test at a time (name + SQL/code) |
| **critique** | Part A step 4 | schema + passing tests | one recommendation at a time |
| **scaffold** | Part B step 4 | finalized architecture doc | one file at a time (path + content) |
| **translate** | Part A step 8 | approved schema (+ target lang/framework) | models/controllers + migrations + API docs |
| **architect** | Part B step 2 | architecture doc + critique-style checklist | one doc-change proposal at a time |

Five agents total. The **critique agent**'s prompt (`prompts/critique.md`) is the architect-authored checklist and is the one file flagged as maintained by software architects. The **architect agent** reuses that same checklist discipline but applies it to the architecture document in Part B step 2 (rather than to a schema). The **translate** agent emits the byproducts approved in correction #8 (migration/rollback SQL + API contract docs) alongside models/controllers.

### `feature` loop (Part A)

```
1. schema = human writes schema.sql                  # gate-free: pure human authoring
2. for each test in test_gen.propose(schema, reqs):
       gate("test", test)  → approved tests accumulate
3. db.run(schema, approved_tests)  → TestReport      # SQLite substrate
4. for each rec in critique.propose(schema):
       gate("critique", rec) → schema mutates on accept
5. if schema changed → goto 2                        # the repeat
6. gate("peer_review", schema)   MANDATORY           # human #2 signs off
7. for artifact in translate.propose(schema):
       gate("translate", artifact) → written to generated/
```

### `newapp` loop (Part B)

```
1. doc = human writes design.md                      # pure human authoring
2. for each change in architect.propose(doc):        # doc-refinement agent
       gate("doc_change", change) → doc mutates
3. loop ends when developer says "done" (NOT when LLM stops suggesting)
4. for each file in scaffold.propose(doc):
       gate("scaffold_chunk", file) → written to app dir
5. consistency check: human reviews doc ↔ about-to-be-designed schema
6. → hand off to the feature loop (Part A)
```

### Stopping rules

- **Feature loop step 5:** exits when a critique round produces **no accepted changes** AND tests still pass — concrete, not "feels solid."
- **Newapp loop step 3:** exits only on **human "done"** — never on "LLM ran out of suggestions."

### Mock endpoints (workflow corrections #2/#3)

`test_gen` reads a `mock_endpoints.md` (or config list) the team maintains; it routes external-API tests through those sanctioned mock endpoints. If a required API lacks a mock endpoint, the agent **flags it** (rather than silently inventing mock data) and the run cannot proceed past that test until one is supplied. Generated mock data is the flagged exception, re-generated when the contract changes.

### Doc → schema consistency (Part B step 5)

Since the feature loop starts with the human writing the schema fresh, this gate is a short human-review screen that surfaces contradictions between the doc and the schema the developer is about to write (e.g., doc says "validate at input layer" but schema has no corresponding constraint to anchor it). It is a checkpoint, not auto-enforcement — the human resolves mismatches by editing either side.

## 6. SQLite test substrate (`db.py`)

SQLite is the **execution engine** for verifying the schema + approved tests, not the persistence store.

```python
def run_tests(schema_sql: str, test_dir: Path, dialect: str = "sqlite") -> TestReport:
    """
    Spin up a fresh in-memory (or temp-file) SQLite DB, load schema.sql,
    then run each approved test. Returns a structured pass/fail report.
    """
```

- **Dialect flag:** production may run Postgres, but tests run against SQLite's dialect for speed. `db.py` applies a thin compatibility layer (strips/flags Postgres-only features it can't honor, warns on unsupported constructs). `translate` is told the real target dialect so generated migrations are production-correct. The spec notes this tradeoff so a green SQLite run is never mistaken for a green Postgres run.
- **Isolation:** every test gets a transaction that's rolled back, so tests don't pollute each other regardless of order.
- **Report feeds the loop:** the orchestrator proceeds to critique (step 4) only when `TestReport` shows all approved tests passing; failures loop back to test generation or schema fix.

## 7. Provider abstraction (`agents/base.py`)

```python
def call_model(messages, config) -> str:
    provider = config["provider"]           # openai | anthropic | openrouter
    base_url = config.get("base_url")       # corporate gateway, Azure, etc.
    model    = config["model"]
    key      = os.environ[config["api_key_env"]]
    if provider == "anthropic": ...         # Anthropic messages API
    else: ...                               # OpenAI-compatible chat/completions
```

- Keys read **only** from env vars named in `config.yaml` — never written to disk, never logged.
- A corporate gateway is just `base_url`; no special-casing.
- Transient HTTP errors: bounded retry with exponential backoff (cap 3 attempts). Non-retryable errors (auth, 4xx) surface immediately with the HTTP status — never swallowed.

## 8. Error handling

- **Malformed LLM output** (e.g., critique returns prose instead of a parseable recommendation): the agent re-prompts once with a format reminder; if still malformed, surfaces the raw output to the human via a gate as `kind="malformed"` so the human decides — never silently drops or auto-retries forever.
- **Test execution failure:** surfaced in the `TestReport`; orchestrator loops back (regenerate or fix schema) rather than proceeding to critique on a broken suite.
- **Resume:** `state.json` per run records current stage and counts of approved tests / critique rounds. `resume` re-enters at that stage, re-reading the run folder's accumulated artifacts. State lives in files, not memory, so any run is resumable.

## 9. Out of scope (v1, YAGNI)

- Web UI — terminal only.
- Multi-user / server mode — single developer per run.
- Automatic PR creation or git operations — developer commits when they choose (per AGENTS.md: never `git push` unless asked).
- Fine-grained token/cost dashboards — a simple per-run token tally appended to `decisions.log` suffices.

## 10. Open items / risks

| Risk | Mitigation |
|------|------------|
| SQLite dialect ≠ production dialect | Dialect flag + compatibility warnings; `translate` targets the real dialect. |
| Critique agent prompt drift over time | `prompts/critique.md` is architect-owned; treat like infra, review in PRs. |
| Resume correctness after schema mutation | `state.json` is the source of truth; run folder artifacts are authoritative, memory is not. |
| LLM proposes too many tests → approval fatigue | Per-test approval is required by design; iteration behavior tuned via the prompt. |
