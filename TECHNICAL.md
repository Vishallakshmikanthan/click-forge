# ClickForge — TECHNICAL

## Design

Pipeline (clickforge/cli.py `run`):

```
pin commit -> baseline pytest -> ideate (14 ideas) -> dedupe/filter
  -> pick 5 diverse -> per task: generate package -> local pre-check
     -> harbor nop -> harbor oracle -> keep/drop+replace -> report
```

- **config.py** — single source of truth: repo URL, base tag 8.5.1,
  40-char base_commit, model name, paths.
- **llm.py** — thin Gemini REST wrapper: JSON mode (responseSchema), temperature
  0.2, 3 retries with backoff, fallback model chain (gemini-3.5-flash ->
  gemini-3.5-flash-lite), SHA-256 response cache in `.cache/`.
- **ideate.py** — builds a repo map (public classes/functions + first docstring
  lines per module via AST) and asks for 14 ideas across 8 categories.
- **dedupe.py** — rule filters (bug-fix/network wording, size 5-150 lines),
  upstream keyword check (`git grep` of new public identifiers on origin/main),
  then an LLM judge that must cite the exact existing click API to drop an idea
  for "already exists" (prevents false-positive drops).
- **generate.py** — stages A-E per idea in a scratch clone at the base commit:
  solution as exact-match find/replace edits (LLM diffs corrupted too often),
  tests gated by a local pre-check (fail pre-patch, pass post-patch, upstream
  suite still green), instruction written from idea+patch behaviour without
  leaking code, deterministic Dockerfile/task.toml.
- **validate.py** — structure check (required files, 40-char base_commit,
  patch touches only src/click/, no test/solution leaks in instruction.md) and
  Harbor runner that parses reward from `<job>/result.json`
  (`stats.evals.*.reward_stats`); `null` reward on errored trials.
- **testlists.py** — fail_to_pass = the task's feature test node IDs;
  pass_to_pass = all 2459 upstream test node IDs at the base commit.

## Harbor packaging (schema confirmed from harbor 0.25.0 source, see docs/harbor_schema_notes.md)

- `instruction.md` is the only file the evaluated agent sees.
- `solution/solve.sh` applies `solution.patch` with `git apply` in /app.
- Verifier runs in **separate** mode (required by harbor lint): the agent's
  final `/app` is exported as a Harbor artifact and re-materialized in the
  verifier container; the regression suite runs from a pristine copy baked
  into the verifier image at /opt/click-base, so agent edits to /app/tests
  cannot affect grading. Reward = 0.0 if any regression test fails, else the
  share of feature tests passing. Tests need no network (only image builds
  fetch from the network).

## Assumptions

- The hackathon Google Doc was not provided; the official template download
  was a PPTX, not a task template. The Harbor 0.25.0 installed package
  (templates, models, linter) was used as the authoritative schema instead.
- Gemini free-tier keys in Dec 2026 cannot use gemini-2.x-flash; 3.5 family
  works. Model names are declared here and in config.py.

## Models and tools used (declared per rules)

- **LLM:** Google Gemini `gemini-3.5-flash` (fallback `gemini-3.5-flash-lite`),
  via the generateContent REST API, temperature 0.2.
- **Coding agent used to build ClickForge:** GitHub Copilot (Copilot SDK in
  VS Code) on a frontier model, running commands and writing code directly.
- **Libraries:** harbor 0.25.0, pytest 9.2.0, pytest-json-ctrf 0.3.5,
  requests, python-dotenv; target repo pallets/click 8.5.1 (BSD-3-Clause).
- **Infra:** Docker Desktop 29.6.1, git 2.55, Python 3.14.6 (host),
  python:3.12-slim (containers).

## Task variation strategy

8 behaviour categories; final selection must cover distinct categories, and
the LLM judge drops behaviour-duplicates. Final 5 (see evidence/ideas_final.json):
command groups (aliases), help-text formatting (group sections),
context/config (env-file loader), error/exit codes (exception->exit mapping),
option handling (deprecation) — with replacements for 3 that failed generation.

## Known limits / honesty

- **2 of 5 tasks** (task_01, task_04) are generated AND validated
  (nop=0.0, oracle=1.0; see evidence/*/validation.json). The other three
  planned ideas repeatedly failed the local test-stage gate within the time
  budget (LLM test-writer invented API surface not in the patch) and were
  honestly recorded in evidence/failures.md; replacement ideas were selected
  but could not be validated before the deadline.
- Mutation testing (Module 6) and the dashboard (Module 8) were NOT run;
  no mutation claims appear anywhere.

## Manual fixes

See docs/manual_fixes.md — none to the task packages themselves; all fixes
went into the pipeline.
