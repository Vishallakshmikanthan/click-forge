# ClickForge

*Forging feature-development tasks from the `pallets/click` repository, automatically.*

ClickForge reads a local clone of `pallets/click` (pinned at release tag **8.5.1**)
and produces Harbor 0.25.x feature-development task packages: instruction,
reference solution patch, feature tests, test manifests, and Docker environment.
Every task is proven with Harbor's **nop** (expected reward 0.0) and **oracle**
(expected reward 1.0) checks.

## Requirements

- Windows/Linux/macOS with Docker Desktop running
- Python 3.10+ (developed on 3.14)
- git
- One LLM API key: `GEMINI_API_KEY` (see `.env.example`)

## Setup

```bash
python -m venv .venv
.venv\Scripts\pip install -e .          # Windows (or: make setup)
.venv\Scripts\pip install "harbor==0.25.*"
copy .env.example .env                   # then paste your key into .env
```

## Run

```bash
clickforge run --count 5     # full pipeline: ideate -> filter -> generate -> validate
clickforge validate          # re-run nop + oracle on tasks/
clickforge report            # write evidence/summary.json
```

LLM responses are cached in `.cache/`, and tasks that already validate are
skipped, so reruns are cheap and reproducible.

## Outputs

- `tasks/` — task packages (`instruction.md`, `solution/`, `tests/` with
  `fail_to_pass.json` / `pass_to_pass.json`, `environment/Dockerfile`, `task.toml`)
- `evidence/` — baseline log, ideas, per-task validation.json, harbor run logs,
  failures.md, summary.json

## Expected runtime

Roughly 30–60 minutes for 5 tasks (LLM generation ~5 min/task, Harbor nop+oracle
~90 s/task including Docker builds).

## Troubleshooting

- `GEMINI_API_KEY is not set` → create `.env` from `.env.example`.
- Harbor `ValueError: Either datasets or tasks must be provided` → the task
  failed `harbor lint`; run `harbor lint tasks/<task>` to see why.
- Reward `null` → environment crash; read `evidence/<task>/runs/last_*_stdout.log`.
