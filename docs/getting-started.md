# Working with LLM-Dev-Workflow — an operator's guide

This is the practical guide for *running* the tool. It walks through one full
session of each loop, shows you exactly what you'll be asked and where your
files land. If you want the *why* behind the design, read
[`spec.md`](spec.md) first; this document is the *how*.

> The single sentence to keep in mind: **you write the design, the LLM fills in
> the gaps, and you approve or reject every single thing it proposes.** Nothing
> the model produces touches the run until you say yes at a gate.

---

## 0. Mental model

There are two entry points, one for each situation:

| You are… | Use | You author first |
|----------|-----|------------------|
| adding a feature to an existing app | `feature` | a SQL schema (`schema.sql`) |
| starting a brand-new app | `newapp` | an architecture document (`design.md`) |

Both loops are built from the same three primitives:

1. **Agents** (`prompts/*.md` + `agents/*.py`) — dumb proposers. Each loads its
   curated prompt, calls the model, and yields proposals *one at a time*. They
   never decide anything.
2. **`gate()`** (`gates.py`) — the *only* approval point. Every proposal is
   shown to you, and you choose `y` / `n` / `edit` / `skip`.
3. **A run folder** (`runs/<timestamp>-<slug>/`) — the audit trail. Every
   decision — including the one-line justification you must type on a reject —
   is appended to `decisions.log`.

State lives in files (`state.json`), never in memory, which is why any run can
be resumed from disk alone.

---

## 1. One-time setup

```bash
# from the repo root
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

cp config.example.yaml config.yaml        # then edit it
```

`config.yaml` has four fields that matter:

```yaml
provider: openai          # openai | anthropic | openrouter
model: gpt-4o
base_url: null            # null = vendor default; or a gateway / Azure URL
api_key_env: LLM_API_KEY  # the NAME of the env var holding your key
```

Two important rules baked into the design:

- **The key is never read from disk.** `config.yaml` only stores the *name* of
  an environment variable. The tool reads the actual secret from that env var
  at call time, so secrets never enter the run folder or `decisions.log`.
- **`config.yaml` is gitignored.** Only `config.example.yaml` is tracked.

So before each session:

```bash
export LLM_API_KEY=sk-...     # name must match api_key_env in config.yaml
```

If your team routes through a corporate gateway, point `base_url` at it — no
other special-casing is needed.

## 2. Tuning behaviour: the prompts

Before your first run, skim `prompts/`. These are plain markdown files the
agents load at runtime — **editing them is the primary way to steer the tool
without touching code.** A few notes:

- **`prompts/critique.md` is architect-owned.** It's the fixed checklist the
  critique agent reviews every schema against (normalisation, FKs/indexes,
  constraints, multi-tenancy, timezone handling, …). Treat it like infra:
  review changes to it in a PR. This is the file that prevents prompt drift.
- **`prompts/test_gen.md`** defines the test-output JSON shape and the
  mock-endpoint rule (see §4).
- **`prompts/translate.md`** sets the artifact order: models → controllers →
  migration up → rollback → API docs.

If you don't like the tests or recommendations you're getting, edit the prompt
and re-run — no code change required.

---

## 3. Walkthrough: the `feature` loop (Part A)

Use this when you already have an app and you're adding a data-backed feature.
You start by writing the schema yourself.

### Step 1 — you write the schema (no LLM)

```sql
-- schema.sql (you author this; it's gate-free by design)
CREATE TABLE users (
  id    INTEGER PRIMARY KEY,
  email TEXT NOT NULL
);
```

Write the requirements in prose, one file:

```markdown
<!-- requirements.md -->
Store users with an email. Email must be unique. Reject nulls.
```

### Step 2 — run the loop

```bash
python cli.py feature \
  --req requirements.md \
  --schema schema.sql \
  --language python --framework fastapi \
  --slug user-auth
```

What happens next, in order:

```
1.  schema      ← written to runs/<run>/schema.sql
2.  tests       ← test_gen proposes tests, ONE AT A TIME, each gated
3.  run_tests   ← approved tests run in SQLite
4.  critique    ← critique proposes schema fixes, one at a time, each gated
5.  (repeat 2-4 until a critique round changes nothing AND tests pass)
6.  peer_review ← MANDATORY human sign-off of the final schema
7.  translate   ← schema → models/migrations/API docs, each file gated
```

### Step 3 — what you actually see (the gates)

For each test, the terminal prints the proposal and asks:

```
[test] should_reject_null_email
------------------------------------------------------------
{
  "name": "should_reject_null_email",
  "type": "should_error",
  "sql": "INSERT INTO users (id, email) VALUES (1, NULL);",
  "expected_error_substring": "NOT NULL"
}
------------------------------------------------------------
approve? [y/n/edit/skip]:
```

Your choices, and what each means:

| Key | Effect | Where it lands |
|-----|--------|----------------|
| `y` | accept as-is | added to approved tests |
| `n` | reject — **you must type a one-line justification** | logged to `decisions.log` with your reason |
| `edit` | opens `$EDITOR` on a temp copy; the saved version is what's used | the edited JSON is used |
| `skip` | abandon this proposal | dropped, not logged as accepted |

The reject-with-justification is structural, not optional — it's how the tool
keeps your critiquing muscles from atrophying. A real example in the log:

```
2026-06-24T14:03:11 | test | should_reject_null_email | ACCEPTED
2026-06-24T14:04:02 | critique | add unique idx (user_id,email) | REJECTED | "too broad for our access pattern"
```

### Step 4 — the stopping rule

You don't decide when to stop. The loop exits **only** when a critique round
produces *no accepted changes* **and** the tests still pass — concrete, not
"feels solid." If critique keeps finding things you accept, the loop keeps
going (regenerating tests against the mutated schema each time).

Then a **mandatory peer-review gate** fires: you sign off on the final schema.
This one can't be skipped — it's the second pair of eyes the methodology demands.

### Step 5 — translate

Finally, the schema is translated into your stack, one file at a time, each
behind a `translate` gate. Accepted files land in:

```
runs/<run>/generated/
  models_user.py
  migrations_001_up.sql
  migrations_002_down.sql
  api_contract.md
  ...
```

Note: file paths from the model are flattened (`models/user.py` →
`models_user.py`) but extensions are preserved. Move them into your app by hand.

---

## 4. The mock-endpoint gate (external APIs)

If a requirement touches an external service (e.g. "charge a card"), the
`test_gen` agent will **not** invent mock data. Instead:

- You maintain a list of sanctioned mock endpoints in `config.yaml`:

  ```yaml
  mock_endpoints:
    - name: payments-service
      url: https://mock.internal/payments
      notes: "stubs POST /charge, GET /refund/:id"
  ```

- `test_gen` routes external-API tests through those. If a required API has no
  mock endpoint, the agent emits a `BLOCKING` proposal:

  ```
  !! BLOCKING: missing mock for payments-service.
     Add a mock endpoint and re-run.
  ```

  The run halts there. You add the endpoint to `config.yaml` and start again.
  This is deliberate: silently inventing mock data is exactly the kind of
  design drift the tool exists to prevent.

---

## 5. Walkthrough: the `newapp` loop (Part B)

Use this when you're greenfield. You start by writing an architecture doc.

### Step 1 — you write the design

```markdown
<!-- design.md (you author this) -->
## scaffolding
FastAPI app, repo pattern.

## validations
TBD

## error_handling
TBD
```

### Step 2 — run it

```bash
python cli.py newapp --doc design.md --dir ./newapp --slug orders-api
```

The loop:

```
1. doc         ← written to runs/<run>/design.md
2. architect   ← proposes targeted SECTION changes (not rewrites), each gated
3. (repeat until YOU say "done" — never when the LLM stops)
4. scaffold    ← writes project files from the finalised doc, each gated
5. consistency ← MANDATORY: you confirm the doc matches the schema you'll write
6. → hand off to the feature loop (you write schema.sql, run `feature`)
```

Two things specific to Part B:

- **The stopping rule is human.** After each architect round you're asked:
  `Architecture doc refined. Are you DONE with the plan? [y/n]`. The loop
  exits only on your `y` — *not* when the model runs out of suggestions. This
  stops the LLM from declaring the design "done" prematurely.
- **The consistency gate can't be skipped.** Before you hand off to write the
  schema, you review whether the doc and the schema you're about to write
  agree (e.g. doc says "validate at input layer" but your schema has no
  matching constraint). It surfaces contradictions; you resolve them by
  editing either side.

Scaffolded files land in the `--dir` you gave (`./newapp` above).

---

## 6. Resuming an interrupted run

Because all state is on disk, a run dropped at any gate is resumable. Each run
has a `state.json` recording its current stage:

```bash
python cli.py resume --run runs/2026-06-24-090000-user-auth
# Resuming run at stage: critique
# Re-run the command that started this run; state.json drives the loop.
```

`resume` reports where you left off; you then re-issue the original command and
the orchestrator picks up from the recorded stage, re-reading the run folder's
accumulated artifacts.

---

## 7. Reading the audit trail

Every run folder is self-explanatory:

```
runs/2026-06-24-090000-user-auth/
  schema.sql          # your schema (mutates as critique is accepted)
  design.md           # Part B only
  tests/approved/     # one .json per approved test
  critique/           # one .md per critique round
  generated/          # translate output
  decisions.log       # every gate decision, with justification on reject
  state.json          # resume marker
```

`decisions.log` is the record that matters most. It's append-only, timestamped,
and includes your rejection justifications verbatim — useful for post-mortems
and for the next person to understand *why* the schema looks the way it does.

---

## 8. Cheat sheet

```bash
# one-time
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml   # edit provider/model/api_key_env
export LLM_API_KEY=sk-...            # name must match api_key_env

# Part A — add a feature (you wrote schema.sql + requirements.md)
python cli.py feature --req requirements.md --schema schema.sql \
  --language python --framework fastapi --slug user-auth

# Part B — new app (you wrote design.md)
python cli.py newapp --doc design.md --dir ./newapp --slug orders-api

# resume
python cli.py resume --run runs/2026-06-24-090000-user-auth

# run the test suite (no LLM calls; everything is mocked)
python -m pytest
```

**The workflow in one line:** you write the schema/doc, the tool walks you
through test → critique → review → translate (or doc → scaffold → review),
and you approve, edit, or reject-with-reason at every step.

If a run feels wrong, the fix is almost always an edit to `prompts/*.md` — not
to the code.
