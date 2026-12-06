# 🔨 ClickForge

### *Forging feature-development tasks from the `pallets/click` repository — automatically.*

> **Innodata AI Hackathon · Track 1 — Coding Task Factory**
> Repo tag: [`submission-v1`](https://github.com/Vishallakshmikanthan/click-forge/tree/submission-v1)

---

## 🧩 The Problem

AI coding benchmarks (like SWE-bench) run on *tasks*: a repo snapshot, a written
feature request, hidden tests, and a reference solution. Today these tasks are
**written by hand** — slow, expensive, and impossible to scale. Evaluating the next
generation of coding agents needs a **factory**, not an artisan.

## 💡 The Solution

ClickForge is an **automated Task Factory pipeline**. Point it at a real open-source
repository (`pallets/click`, pinned to release **8.5.1**) and it forges complete,
**provably valid** feature-development task packages in **Harbor 0.25.x** format —
instruction, solution patch, feature tests, test manifests, and Docker environment —
each one verified by Harbor's own **nop** and **oracle** checks.

**No invented results. No hand-edited tasks. Every reward comes with a log.**

---

## 🏆 Results (verified, not claimed)

| Task | Feature | Category | nop | oracle | Status |
|---|---|---|---|---|---|
| `task_01_command-group-aliases` | Subcommand aliases on `click.Group` | command groups/chaining | **0.0** | **1.0** | ✅ valid |
| `task_04_context-exit-code-map` | Exception → exit-code mapping on Context | error/exit-code behaviour | **0.0** | **1.0** | ✅ valid |

- **Base:** `pallets/click` tag `8.5.1` → commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Baseline:** 2350 tests passed, 0 failed ([evidence/baseline.log](evidence/baseline.log))
- **Manifests per task:** `fail_to_pass` (3–4 new feature tests) + `pass_to_pass` (**2459** upstream regression tests)
- **Proof:** [evidence/summary.json](evidence/summary.json) + per-task `validation.json` + raw Harbor run logs
- 3 further ideas failed the pipeline's own quality gates and were **dropped and honestly recorded** — see [evidence/failures.md](evidence/failures.md)

---

## 🔄 The Pipeline

```
 pin commit ──► baseline pytest (2350 ✓)
      │
      ▼
 ideate ──── 14 feature ideas from an AST-derived repo map (Gemini)
      │
      ▼
 dedupe ──── rule filters (no bug-fixes, no network, size 5–150 lines)
           + upstream check (git grep of new API names on origin/main)
           + LLM judge (must cite the exact existing API to reject)
      │
      ▼
 select ──── 5 most behaviourally-different ideas (distinct categories)
      │
      ▼
 generate ── per idea, in a scratch clone at the base commit:
      │        A. solution patch (LLM edits, git apply-able)
      │        B. feature tests (MUST fail pre-patch, pass post-patch,
      │           upstream suite must stay green — enforced locally)
      │        C. instruction.md (behaviour only, zero solution leakage)
      │        D. Dockerfile (pinned commit + pinned pytest)
      │        E. task.toml (40-char base_commit, BSD-3-Clause)
      ▼
 validate ── harbor run -a nop    → expect reward 0.0
             harbor run -a oracle → expect reward 1.0
             (max 3 retries with error feedback, else drop + replace)
      │
      ▼
 report ──── evidence/summary.json + full logs
```

---

## 🏛️ Architecture

```
clickforge/
├── cli.py         # clickforge run --count 5 | validate | report  (resumable)
├── config.py      # single source of truth: repo, 40-char commit, model, paths
├── llm.py         # thin Gemini REST wrapper — JSON mode, retries, response cache
├── ideate.py      # repo map (AST: public API + docstrings) → 14 ideas
├── dedupe.py      # rule filters + upstream git-grep + evidence-demanding LLM judge
├── generate.py    # stages A–E; local pre-checks before any Docker run
├── testlists.py   # fail_to_pass / pass_to_pass manifests
├── validate.py    # structure check + Harbor runner + reward parsing
└── report.py      # evidence aggregation

tasks/             # OUTPUT: Harbor task packages
evidence/          # OUTPUT: baseline, ideas, rewards, logs, failures, summary
docs/              # schema notes, plan, demo script, manual fixes (none)
```

### Harbor packaging (schema confirmed from Harbor 0.25.0 source)

- `instruction.md` is the **only** file the evaluated agent ever sees.
- The **oracle** agent runs `solution/solve.sh` → `git apply solution.patch`.
- The **verifier** runs in a **separate container** (required by `harbor lint`):
  the agent's final `/app` crosses over as a Harbor *artifact*, while the 2459-test
  regression suite runs from a **pristine copy baked into the verifier image** —
  so a cheating agent can't edit tests to fake a pass.
- **Reward rule** (computed in the verifier): `0.0` if any regression test fails,
  otherwise the share of feature tests that pass (`1.0` = all).

---

## 🛠️ Tech Stack

| Layer | Choice |
|---|---|
| Language | Python 3 (3.14 host, 3.12 containers) |
| Task format & validation | **Harbor 0.25.0** (`nop` + `oracle` agents) |
| LLM | Google **Gemini 3.5 Flash** (REST, JSON-schema mode, temperature 0.2) |
| Target repo | `pallets/click` **8.5.1** (BSD-3-Clause) |
| Testing | pytest 9.2 + pytest-json-ctrf |
| Environments | Docker (python:3.12-slim), git |
| Config/secrets | python-dotenv (keys in `.env`, never committed) |

---

## 🔬 Methodology — how quality is enforced

1. **Pinned, proven base.** Latest stable release tag, resolved to a full 40-char
   commit; the entire upstream suite must pass before anything else runs.
2. **Novelty by evidence.** An idea is rejected as "already exists" only when the
   judge names the exact existing click API — or a `git grep` of the new public
   identifier hits `src/`, docs, or the changelog on upstream `main`.
3. **Diversity by construction.** Ideas span 8 behaviour categories; the final 5
   must cover distinct categories (aliases, exit codes, help formatting, option
   handling, config handling).
4. **Tests that bite.** Feature tests must *fail* on the pristine repo and *pass*
   with the patch — verified locally in seconds before any Harbor run.
5. **No leakage.** `instruction.md` is lint-checked for references to tests,
   patches, or manifests; the solution patch may touch only `src/click/`.
6. **Honesty as a feature.** Every attempt, failure, and replacement is written
   to `evidence/`. `docs/manual_fixes.md` records manual interventions: **none**.

---

## 🚀 Quickstart

```bash
git clone https://github.com/Vishallakshmikanthan/click-forge
cd click-forge
python -m venv .venv && .venv\Scripts\pip install -e . "harbor==0.25.*"
copy .env.example .env      # add your GEMINI_API_KEY

clickforge run --count 5    # full pipeline (resumable, cached)
clickforge validate         # re-run Harbor nop + oracle on tasks/
clickforge report           # rebuild evidence/summary.json
```

Or in Docker:

```bash
docker build -t clickforge .
docker run --rm -e GEMINI_API_KEY=$GEMINI_API_KEY \
  -v /var/run/docker.sock:/var/run/docker.sock clickforge clickforge report
```

**Expected runtime:** ~30–60 min for 5 tasks (LLM generation ≈ 5 min/task,
Harbor validation ≈ 90 s/task with warm Docker cache).

---

## 📁 Repository Map

| Path | What it is |
|---|---|
| [tasks/](tasks) | Generated Harbor task packages (the product) |
| [evidence/](evidence) | Baseline, ideas, rewards, logs, failures, summary |
| [clickforge/](clickforge) | The pipeline source |
| [docs/](docs) | Plan, Harbor schema notes, demo script, manual-fixes log |
| [TECHNICAL.md](TECHNICAL.md) | Deep dive: design, assumptions, model declarations |
| [ClickForge_Idea_Submission.pptx](ClickForge_Idea_Submission.pptx) | Hackathon idea deck |

## ⚖️ Honest limits

- **2 of the planned 5 tasks** are fully validated (nop 0.0 / oracle 1.0) at
  submission time. Three ideas repeatedly failed the test-stage gate and were
  dropped per protocol; replacements were selected but not validated before the
  deadline. All details: [evidence/failures.md](evidence/failures.md).
- Mutation testing and the results dashboard are designed but not run; no claims
  are made about them.

---

*Built with an AI pair-programmer (GitHub Copilot), Google Gemini, Harbor, Docker, and pytest.
Every model and tool is declared in [TECHNICAL.md](TECHNICAL.md).*
