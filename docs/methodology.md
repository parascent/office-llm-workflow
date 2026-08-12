# LLM in Development Workflow

> **Provenance:** this is the original methodology note, verbatim from the
> source Obsidian vault (`ProgrammingTips/LLM in Development Workflow.md`).
> It is the spec this repo implements. The tool's design spec lives at
> [`spec.md`](spec.md); the build plan at [`plans/`](plans/).

> A methodology for integrating LLMs into a corporate development team's flow — **without letting developers lose fundamental skills** like data architecture, system design, and critical thinking.
>
> Core principle: **the developer thinks and designs; the LLM tests, critiques, and implements.** The LLM is never allowed to do the upstream design work, because that is exactly the skill we want humans to keep.
>
> **Runnable implementation:** `~/code/personal/llm-dev-workflow/` (its own git repo). Spec: `docs/spec.md`. Build plan: `docs/plans/`.

## The Problem

If LLMs are allowed to design schemas and architecture from the start, developers stop practicing the foundational skills that make them good engineers (data modelling, thinking about constraints, understanding the shape of data). Over time the team becomes dependent and loses the ability to evaluate or fix the LLM's output.

The goal of this workflow is to keep the human in the driver's seat on **design decisions**, while letting the LLM accelerate **verification, critique, and translation/implementation**.

---

## Tooling note: dedicated agents for each workflow

Both Part A (feature work) and Part B (new app) are run by **dedicated, team-curated agents** rather than ad-hoc chat sessions. Each agent is a fixed, reviewed prompt + tool configuration that standardises how the LLM behaves across the whole team. This makes the workflow reproducible — every developer gets the same level of test generation, critique, and scaffolding regardless of how well they happen to prompt.

The most important of these is the **critique agent** (see Part A, step 4), which is authored and maintained by the team's **software architects** so that design judgement is encoded once, at the source, rather than rediscovered by each developer.

---

## Part A — Feature work on an existing app

### 1. Developer designs the SQL schema (human-only)

Given a set of requirements, the developer **manually** designs the SQL tables to fit them. No LLM yet. This forces the developer to think about entities, relationships, constraints, and the shape of the data.

### 2. LLM writes tests — one at a time, each explicitly approved (human gate)

The developer hands the schema + the requirements to the test-generation agent, which produces tests for the SQL calls the requirements imply.

- **Each test is generated and reviewed separately.** The agent proposes one test; the developer **explicitly approves it** before it is added to the suite, and before the next one is generated. This stops bad tests (that encode the LLM's own misunderstanding of the requirement) from being batched in and giving false confidence.
- **External APIs:** the team **mandates that every external API expose a mock endpoint** that tests run against. The agent uses these sanctioned mock endpoints rather than generating throwaway mock data from a snapshot, so tests don't silently drift when a real third-party contract changes. (If an API genuinely cannot provide a mock endpoint, the agent may generate mock data, but that is the exception and must be flagged for re-generation when the contract changes.)

### 3. Run the tests

Execute the approved tests against the developer's schema.

### 4. Critique agent reviews the structure (architect-authored prompt)

Once tests pass, the schema is handed to the **critique agent** — a dedicated agent whose prompt is written and maintained by the team's software architects. It reviews the schema against a fixed, team-wide checklist (normalisation, indexes, constraints, missing fields, types, orphan risk, cascade rules, soft-delete strategy, audit columns, multi-tenancy, timezone handling, etc.) and returns recommendations.

Because the prompt is curated by architects, every developer gets the same depth of critique instead of whatever quality they happened to ask for.

### 5. Developer applies worthwhile recommendations (human judgment, with a justification rule)

The developer evaluates each recommendation and decides which to accept. Accepted changes are applied to the SQL table structure.

- **Justification rule:** for every recommendation the developer **rejects**, they must write a **one-line justification**. This forces genuine engagement with each suggestion and prevents review fatigue from quietly rubber-stamping the LLM back into the design seat (the exact failure mode this workflow exists to prevent).

### 6. Repeat

Loop steps 2–5 (regenerate/adjust tests, re-run, re-critique) until the architecture is solid.

### 7. Human peer review of the final schema (human gate)

Before any code is generated, the finalised schema gets a **human peer review** by another developer. This is the last safety net for the skill we're protecting — a solo run through the loop can still converge on a mediocre schema because the LLM agreed throughout, so another human engineer must sign off.

### 8. Translate to the project's language

Once the schema passes peer review, the developer has the LLM **translate the schema into the actual project's language and framework** — models, controllers, migrations, repositories, etc. — all generated against the approved design.

At the same step, also have the LLM generate the cheap, high-value byproducts that fall out of a finalised schema:
- **Migration and rollback SQL.**
- **API contract documentation** (request/response shapes derived from the models).

---

## Part B — Starting a brand-new app

### 1. Developer writes a scaffolding / architecture document (human-only)

Before any code, the developer writes a **short design document** that explains:

- How the **scaffolding** should look (project structure, layers, modules).
- How **jobs / background tasks** should run.
- **Where and how** different **validations** happen (input layer, domain layer, etc.).
- How **error handling** is done.

### 2. Iterate on the document with the LLM

The developer discusses the document with the LLM and uses its **suggestions to refine** the plan. The human stays in control of decisions; the LLM acts as a sounding board.

### 3. LLM suggests changes — with a hard human-approval gate

The developer asks the LLM to suggest changes to the document. This stage is the most likely place for the LLM to **silently take over design**, because "perfectly planned" is an LLM-flatterable target with no objective finish line. So:

- The LLM proposes changes in **discrete, reviewable chunks**.
- **Each proposed change requires explicit human approval** before it is folded into the document.
- The loop ends when the **developer** declares the plan complete — not when the LLM runs out of suggestions.

### 4. LLM does the scaffolding

With the plan locked, the developer has the LLM **generate the scaffolding** (folder structure, boilerplate, base classes, configs).

### 5. Review doc → schema consistency (human gate)

Part B's architecture document already made decisions that constrain the schema (where validations live, how jobs run, error-handling strategy). Before switching into feature work, the developer checks that the **SQL schema they're about to design is consistent with the document** — e.g. validation locations implied by the doc match what the schema/table constraints allow, job/queue fields exist where the doc says jobs run, audit/error columns exist where the doc's error handling needs them.

This closes the gap between Part B's design and Part A's schema so the two halves don't quietly contradict each other.

### 6. Enter Part A (the SQL process)

Now that the app shell exists and the doc and schema are aligned, switch into the **feature workflow (Part A)**: developer designs SQL → tests generated one-by-one with approval → critique agent → developer approves with justifications → peer review → LLM translates.

---

## Why this ordering matters

| Stage                                               | Who                                                                         | Why                                                                                               |
| --------------------------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Requirements → schema design                        | **Human**                                                                   | This is the core skill we must preserve.                                                          |
| Schema → test generation (one at a time)            | LLM proposes, **human approves each**                                       | Mechanical generation suits the LLM; per-test approval stops it from baking in misunderstandings. |
| Schema critique / recommendations                   | **Critique agent** (architect-authored prompt) suggests, **human approves** | Standardised, team-wide design judgement; human keeps the final call.                             |
| Schema → models/controllers + migrations + API docs | LLM                                                                         | Translation and byproduct generation against an approved design is safe to automate.              |
| Final schema → peer review                          | **Human**                                                                   | Last safety net before code generation.                                                           |
| New app → architecture doc                          | **Human**                                                                   | System design is a skill we protect.                                                              |
| Doc refinement                                      | LLM proposes, **human approves each change**                                | Sounding board only — hard gate stops silent takeover.                                            |
| Doc → scaffolding                                   | LLM                                                                         | Boilerplate is safe to automate once the plan is fixed.                                           |

The common thread: **the human always makes the design decisions first, and the LLM's role is to verify, critique, and execute against a human-authored design — with explicit approval gates wherever the LLM could otherwise drift into designing.**
