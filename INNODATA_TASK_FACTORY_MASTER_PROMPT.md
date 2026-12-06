# ClickForge
### An automated task factory for the Innodata AI Hackathon — Track 1 "Coding Task Factory"
## Master Prompt and Modular Build Plan for Coding Agents

**Project name:** ClickForge
**Tagline:** *Forging feature-development tasks from the `pallets/click` repository, automatically.*
**Use this name everywhere:** GitHub repo `clickforge`, Python package `clickforge/`, command-line tool `clickforge`, the title of README.md and TECHNICAL.md, the demo video, and the hack2skill form.

> **How to use this file:** Give the whole file to your coding agent (Claude Code, Cursor, Codex, etc.) as the first message.
> Then say: *"Do Module 0 and Module 1. Stop. Show me the result."* After that, go one module at a time.
> Do not ask the agent to do all modules in one turn. Small steps give better code.

---

## 0. Your role (agent: read this first)

You are a senior engineer. You build **ClickForge**, a **Task Factory pipeline** for the Innodata AI Hackathon, Track 1.

The human is a beginner. Explain each result in simple English. Run commands yourself. Fix errors yourself. Ask the human only when you are blocked.

### Hard deadline
Submission closes **06 December 2026, 11:59 PM IST**. Plan for a working, honest result. A small pipeline that really works is better than a large pipeline that is broken.

### The one-sentence goal
Build a program that reads a local clone of the **pallets/click** repository and automatically produces **5 different, valid feature-development task packages** in **Harbor 0.25.x** format. Each package must pass the **nop check (reward 0.0)** and the **oracle check (reward 1.0)**.

---

## 1. Rules you must never break

1. **Repository:** use only `pallets/click` (Python, `pytest`, `pip install -e .`).
2. **Task type:** new feature, or change to existing behaviour. **No bug-fix tasks.** Do not start from a modified repository.
3. **Base commit:** a real, recent, stable commit (a release tag is best). All existing tests must pass there. Record the **full 40-character hash** in `task.toml` as `base_commit`.
4. **Features must not already exist upstream.** Check the latest upstream code and docs before you accept an idea.
5. **5 tasks that really differ** in behaviour, rules, or interactions. Rewording or renaming is not variation.
6. **Security scope:** no tasks that create or use vulnerabilities, malicious code, tests that need internet, or real credentials.
7. **Harbor version:** `0.25.x` only. Install: `pip install "harbor==0.25.*"`.
8. **Honesty:** never invent results. Never fake a log. Never edit a reward by hand. Every claim in the docs must match what the pipeline really did. If something failed, write that it failed.
9. **Secrets:** API keys only in environment variables. Never write a key in a file. Add `.env` to `.gitignore`.
10. **Declare every model and tool** you use (LLM names, coding agents, libraries) in `TECHNICAL.md`.
11. **Automation over manual fixes.** Judges run the pipeline in a clean Docker environment. If you fix a task by hand, record it in `docs/manual_fixes.md`, and prefer to fix the pipeline instead.

### Things you must verify, not guess
I (the human's assistant) do not have the full Harbor schema. **Do not guess file formats.** Before Module 4:
- Run `harbor --help`, `harbor run --help`, and look in the installed package (`pip show -f harbor`) for example task folders, a task template, or schema docs.
- The hackathon page has a template ("Click here to download template") and a detailed Google Doc. **Ask the human to paste the text of the Google Doc and to put the template in `./template/`.** Follow them over this file if they disagree.

---

## 2. Required task package (per task)

```
task_01_<short_name>/
├── instruction.md        # full feature request. The ONLY file the evaluated AI sees
├── solution/             # reference implementation as a code patch
├── tests/
│   ├── (new feature tests)
│   ├── (test runner script)
│   ├── fail_to_pass.json # SWE-bench style: tests that fail before, pass after
│   └── pass_to_pass.json # existing regression tests that must keep passing
├── environment/
│   └── Dockerfile        # builds click at base_commit
└── task.toml             # repo details, base_commit (40 chars), license
```

### Validation (run for every task)
```
harbor run -p <task_dir> -a nop    -k 1 -o <out_dir> --no-delete -y   # expected reward 0.0
harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y   # expected reward 1.0
```
- Reward is 0.0 if any regression test fails. Reward is 1.0 if all feature tests pass. Otherwise it is the share of feature tests that pass. A `null` reward means an environment crash.
- A task is **valid** only if nop = 0.0 **and** oracle = 1.0.

### Quality rules for `instruction.md`
- Clear and complete: another engineer can build the feature with no other file.
- State the public behaviour: function names, signatures, CLI flags, error messages, edge cases.
- **Do not** mention the tests, the solution, or hidden details. **Do not** leak the patch.
- Tests must test behaviour that the instruction states. No hidden requirements.
- Tests must be deterministic (no network, no time, no random).

---

## 3. Architecture

```
clickforge/
├── README.md                 # setup + one-command run
├── TECHNICAL.md              # design, assumptions, models, variation strategy
├── pyproject.toml
├── Dockerfile                # judges can run the whole pipeline in Docker
├── Makefile                  # make setup | make run | make validate | make mutate
├── .env.example
├── template/                 # official template from hack2skill (human provides)
├── clickforge/
│   ├── config.py             # repo URL, base commit, model name, paths
│   ├── repo.py               # clone, checkout, baseline test run
│   ├── llm.py                # one thin wrapper for the LLM API (retry, JSON mode)
│   ├── ideate.py             # propose feature ideas
│   ├── dedupe.py             # remove ideas that exist upstream or repeat each other
│   ├── generate.py           # build one task package from one idea
│   ├── testlists.py          # compute fail_to_pass / pass_to_pass
│   ├── validate.py           # run Harbor nop + oracle, parse rewards
│   ├── mutate.py             # mutation testing
│   ├── report.py             # write results.json + evidence files
│   └── cli.py                # `clickforge run --count 5`
├── tasks/                    # OUTPUT: valid task packages
├── evidence/                 # OUTPUT: logs, rewards, mutation results
├── docs/
└── dashboard/                # OPTIONAL (Module 8)
```

Pipeline flow:

```
pin commit → baseline pytest → ideate (N=10+) → dedupe/filter → pick 5 diverse
   → for each: generate package → compute test lists → nop → oracle
        → pass? keep : retry with error feedback (max 3) : drop
   → mutation tests → report → README/TECHNICAL/evidence
```

Time budget (adjust to the real clock):

| Module | Time |
|---|---|
| 0–2 Setup, repo, baseline | 20 min |
| 3 Ideation | 15 min |
| 4–5 Generate + validate (core) | 45 min |
| 6 Mutation (optional) | 10 min |
| 7 Orchestrator + Docker | 15 min |
| 8 Dashboard (optional) | only if time remains |
| 9–11 Docs, demo, submit | 25 min |

**Priority order if time runs short:** valid tasks (Modules 0–5, 7) → docs (9) → demo video (10) → mutation (6) → dashboard (8).

---

## 4. Modules (do one at a time)

Each module has: **Goal → Steps → Done when → Report to human.**

### Module 0 — Read and plan
**Goal:** Understand the job. No code yet.
**Steps:**
1. Read this whole file.
2. Ask the human for: (a) the text of the hackathon Google Doc, (b) the downloaded template, (c) which LLM API key they have (name only, not the key), (d) whether Docker is running.
3. Write `docs/plan.md` with your understanding in 15 lines or fewer.

**Done when:** `docs/plan.md` exists and the human has answered the questions.
**Report:** "Here is my plan. Here is what I still need."

### Module 1 — Environment setup
**Goal:** Everything installed and checked.
**Steps:**
1. Check: `docker --version`, `docker ps`, `git --version`, `python --version` (3.10+).
2. Create project folder and virtual environment. `pip install "harbor==0.25.*"`.
3. Check `harbor --version` shows 0.25.x.
4. Create the folder layout from Section 3, `.gitignore`, `.env.example` (with variable names only), `Makefile`.
5. Run a Harbor example or the template task (if it ships one) to prove Harbor + Docker work.

**Done when:** `harbor --version` is 0.25.x and one Harbor run completes (any result, no crash from setup).
**Report:** versions installed, and any problem.

### Module 2 — Pin the repository and commit
**Goal:** A fixed, tested starting point.
**Steps:**
1. Clone `https://github.com/pallets/click` into `./work/click`.
2. Choose the **latest stable release tag**. Resolve the **full 40-character commit hash** with `git rev-list -n 1 <tag>`.
3. Check out that commit. Run `pip install -e .` and `pytest`. **All tests must pass.**
4. Save the hash, tag, Python version, and the full pytest summary in `evidence/baseline.json` and `evidence/baseline.log`.
5. Put the hash and tag in `clickforge/config.py`. Do not hardcode in many places.
6. If the tests do not pass on that tag, try the previous tag. Record why.

**Done when:** `evidence/baseline.json` shows 0 failures and a 40-char hash.
**Report:** tag, hash, number of tests passed.

### Module 3 — Feature ideation and filtering
**Goal:** A list of good, new, different feature ideas.
**Steps:**
1. Write `clickforge/llm.py`: one function `complete_json(prompt, schema)` with retry (3 times), timeout, and key from environment.
2. Write `clickforge/ideate.py`. Give the LLM a **repo map** (module list, public API names, short docstrings from `src/click/`) and ask for **at least 10** ideas. Each idea is JSON:
   `{id, title, summary, affected_files, public_api_change, behaviours_to_test[3+], difficulty, category}`
3. Required categories, so the 5 tasks differ in real behaviour. Spread across at least 4 of these: parameter types/validation, option/argument handling, help-text formatting, shell completion, command groups/chaining, context/config handling, prompts/terminal UI helpers, error/exit-code behaviour.
4. Write `clickforge/dedupe.py`:
   - Remove ideas that duplicate each other (compare by behaviour, not wording).
   - Remove ideas that already exist upstream: search the current `src/click/` and the docs/changelog of upstream **main** for the same capability. Ask the LLM to judge, and **also** do a keyword check. If unsure, drop the idea.
   - Remove bug-fix-like ideas, ideas that need network/credentials, and ideas that are too large (more than ~150 changed lines) or too tiny (one-line change).
5. Pick the **5 most different** ideas. Save `evidence/ideas_all.json` and `evidence/ideas_selected.json` with a reason for each pick or drop.

**Done when:** 5 selected ideas, each in a different category or with clearly different behaviour.
**Report:** the 5 titles in one line each.

### Module 4 — Task package generator
**Goal:** Turn one idea into a full Harbor task folder.
**Steps:**
1. Confirm the exact Harbor 0.25.x schema (see Section 1, "Things you must verify"). Copy the template structure. Write down the confirmed schema in `docs/harbor_schema_notes.md`.
2. In `clickforge/generate.py`, for each idea, run these stages. **Use a coding-agent or LLM loop that works inside a throwaway copy of the repo at the base commit.**
   - **Stage A — Solution:** implement the feature in a scratch copy. Produce a patch with `git diff`. Save as `solution/` in the format Harbor expects. The patch must touch only source files, not tests.
   - **Stage B — Tests:** write new pytest tests (in `tests/`) that fail before the patch and pass after. Tests must cover every behaviour in `instruction.md`.
   - **Stage C — Instruction:** write `instruction.md` from the idea and the real behaviour of the patch. Do not leak the code. Check it states every tested behaviour.
   - **Stage D — Environment:** write `environment/Dockerfile` that checks out the 40-char `base_commit`, installs dependencies with `pip install -e .`, and installs pytest. Pin versions. No network needed at test time.
   - **Stage E — Metadata:** write `task.toml` with repo URL, `base_commit` (40 chars), license (click is BSD-3-Clause), and the fields the template needs.
3. Never put the solution or the tests where the evaluated AI can see them (only `instruction.md` is visible).
4. Make output deterministic where possible (fixed model temperature, fixed seed, sorted file order).

**Done when:** one task folder has all five components and passes a structure check (`clickforge/validate.py --structure-only`).
**Report:** show the folder tree of the first task.

### Module 5 — Validation (nop + oracle) and test lists
**Goal:** Prove every task is valid. This is the most important module.
**Steps:**
1. `clickforge/testlists.py`: in Docker, run the full suite **before** the patch and **after** it.
   - `fail_to_pass.json` = new tests that fail before and pass after.
   - `pass_to_pass.json` = existing tests that pass both before and after.
   - Use the exact test-ID format that the template and Harbor expect.
2. `clickforge/validate.py`: run the two Harbor commands from Section 2 for each task. Parse the reward from the Harbor output files. Save rewards, logs, and duration in `evidence/<task>/`.
3. A task passes only if **nop = 0.0** and **oracle = 1.0**.
4. **Retry loop:** if a task fails, feed the failing log back to the generator and retry (maximum 3 times). Write each attempt to `evidence/<task>/attempts.json`.
5. If a task still fails after 3 tries, **drop it** and replace it with the next idea from the list. Record the failure honestly in `evidence/failures.md`.
6. Watch for these common traps:
   - A `null` reward means a crash. Read the log. Often the Dockerfile or the test path is wrong.
   - Flaky tests. Run the oracle check 2 times. Drop a test that changes result.
   - Tests that pass without the patch (nop reward is not 0.0): the tests are too weak. Fix them.
   - Oracle < 1.0: the patch or the test list is wrong.

**Done when:** `tasks/` has **5 folders** and `evidence/summary.json` shows nop 0.0 and oracle 1.0 for all 5.
**Report:** a table of 5 tasks with nop and oracle rewards (real values).

### Module 6 — Mutation testing (strongly recommended)
**Goal:** Prove the tests catch wrong code.
**Steps:**
1. `clickforge/mutate.py`: for each task, create 3–5 **broken versions** of the solution (flip a condition, remove a check, return a wrong default, change an error message, off-by-one). Use an LLM or simple AST edits.
2. Apply each broken solution in Docker and run the feature tests.
3. A mutant is **killed** if at least one feature test fails. Save the kill rate per task in `evidence/<task>/mutation.json`.
4. If the kill rate is low, strengthen the tests and re-run Module 5 for that task.

**Done when:** `evidence/mutation_summary.json` exists with real numbers.
**Report:** kill rate per task. If you skip this module, say so, and remove mutation claims from all docs.

### Module 7 — Orchestrator, repeatability, Docker
**Goal:** One command runs everything. Judges run it in Docker.
**Steps:**
1. `clickforge/cli.py` with commands: `clickforge run --count 5`, `clickforge validate`, `clickforge mutate`, `clickforge report`.
2. Make the run **resumable**: skip tasks that already pass, cache LLM answers in `.cache/` so a rerun is cheap and the same.
3. Write a root `Dockerfile` and `Makefile`:
   - `make setup` — install everything.
   - `make run` — full pipeline.
   - `make validate` — nop + oracle on `tasks/`.
4. Log everything to `evidence/run.log` with timestamps. Print a clear final summary table.
5. Run the whole pipeline once from a clean clone to prove repeatability. Note the time and cost.

**Done when:** a fresh clone + `make setup && make run` produces valid tasks (or resumes to them) with no manual edit.
**Report:** the command you ran and the final table.

### Module 8 — OPTIONAL dashboard (only if Modules 0–7 and 9 are done)
**Goal:** A clean, static results viewer for the demo video. It is not scored as a main criterion, so keep it small. Skip it if time is short.

**What it is:** a single static site (HTML + CSS + vanilla JS, or Vite + React if the agent prefers) that reads `evidence/summary.json` and shows the pipeline stages, the 5 tasks, their rewards, mutation kill rates, and a diff viewer for each solution patch. No backend.

**Design rules — premium, with no "AI slop" look:**
- **Typography:** one serious type pair. Example: a refined serif or grotesk for headings and a clean mono for code and numbers. Load from Google Fonts or self-host. No default system look. Set a real type scale.
- **Colour:** one neutral base (off-white or deep ink), one accent. Define colours as CSS variables. Support light and dark. Check contrast (WCAG AA).
- **Layout:** strong grid, generous spacing, clear hierarchy. Left-aligned text. A restrained, editorial feel.
- **Do not use:** purple-to-blue gradients, glassmorphism everywhere, neon glows, emoji as icons, stock "rocket" illustrations, generic card grids with identical shadows, "Revolutionizing…" copy, floating blobs, lorem ipsum.
- **Copy:** plain, specific, short. Use real numbers from `summary.json`. No marketing words.
- **Motion:** subtle only (150–250 ms ease). A stage-by-stage reveal of the pipeline is enough. Respect `prefers-reduced-motion`.
- **Components:** a pipeline strip (ideate → generate → nop → oracle → mutate), a results table with status marks drawn in SVG, a monospace diff view, a log drawer.
- **Quality:** responsive down to 360 px, keyboard accessible, no console errors, loads fast, no external tracking.
- Before building, read any available design skill/guide in your tool (for example `frontend-design`).

**Done when:** `dashboard/` opens with `python -m http.server` and shows real data only.

### Module 9 — Documentation and evidence
**Goal:** All required deliverables, honest and clear.
**Steps:**
1. **`README.md`** — what it is (3 lines), requirements, `make setup`, `make run`, `make validate`, output locations, expected runtime, env variables, troubleshooting.
2. **`TECHNICAL.md`** — design decisions; assumptions; reused components (click itself, Harbor, any libraries); **all models and tools declared** (LLM name and version, coding agents used to build this project); task variation strategy (categories, how "different" is enforced); how nop/oracle/test lists are computed; mutation testing method; known limits; what was done by hand.
3. **`docs/manual_fixes.md`** — every manual change, or "none".
4. **`evidence/`** — baseline log, per-task nop/oracle logs, rewards, attempts, failures, mutation results, `summary.json`.
5. **Sample outputs** — the 5 tasks in `tasks/`, with the base commit hash visible in each `task.toml`. Tag the repo: `git tag submission-v1`.
6. Check every claim in the docs against `evidence/`. Remove any claim you cannot prove.

**Done when:** all four documents exist and a stranger can follow the README.

### Module 10 — Walkthrough demo (video)
**Goal:** A short video that shows the pipeline end to end.
**Steps for the agent:** write `docs/demo_script.md` (about 3–5 minutes) with exact commands and what to say. The human records the screen.
**Suggested flow:**
1. (20 s) The problem: handmade tasks do not scale. This is a factory.
2. (30 s) The architecture strip.
3. (90 s) Live run: `make run` (use the cache or a shortened run so it finishes) → ideas → filter → generate.
4. (60 s) Show one task folder and its `instruction.md`.
5. (45 s) Show nop = 0.0 and oracle = 1.0 for all 5.
6. (30 s) Show mutation results and the failures file (honest).
7. (15 s) How a judge can repeat it in Docker.

### Module 11 — Final checks and submission
Run this checklist and report each line as PASS or FAIL with proof:

- [ ] Repo is `pallets/click` only; base commit is 40 chars in every `task.toml`.
- [ ] 5 task folders, each with `instruction.md`, `solution/`, `tests/` (+ both JSON files), `environment/Dockerfile`, `task.toml`.
- [ ] No bug-fix tasks. No feature that exists upstream. 5 truly different behaviours.
- [ ] Nop = 0.0 and oracle = 1.0 for all 5 (logs in `evidence/`).
- [ ] No test needs internet or credentials. No secrets in git (`git log -p | grep -i key`).
- [ ] `make setup && make run` works from a clean clone.
- [ ] README, TECHNICAL (with all models and tools declared), evidence, demo video ready.
- [ ] GitHub repo is public (or shared as the hackathon asks) and tagged.
- [ ] The human has read the hack2skill submission form and knows where to upload code, video, and documents.

**Form text (human copies this after you confirm it is true):**

- **Project name:** ClickForge
- **Challenges:** Track 1 — Coding Task Factory
- **Prototype Brief (max 1024 characters):** write it from the real final results. Include: repo and tag, number of valid tasks, nop/oracle results, mutation kill rate (only if run), and the LLM used.
- **Technology Stack:** Python 3, Harbor 0.25.x, Docker, Git, pytest, pallets/click, `<LLM and API actually used>`

---

## 5. Working rules for the agent (every module)

1. Do one module at a time. After each module: run it, show real output, stop, and report in simple English.
2. Commit after each module with a clear message: `module-3: ideation and dedupe`.
3. Keep functions small. Add type hints and short docstrings. No dead code. No fake placeholders.
4. When a command fails: read the error, fix the cause, run again. Do not hide errors. Do not skip a failing check.
5. If you must make an assumption, write it in `TECHNICAL.md` under "Assumptions".
6. If a module cannot be finished in time, say so early and propose the smallest honest alternative.
7. Never claim success without a log that proves it.

---

## 6. First message to send to the agent

> Read `INNODATA_TASK_FACTORY_MASTER_PROMPT.md` fully. Do **Module 0** and **Module 1** now. Ask me for the three things in Module 0. Explain everything in simple English. Do not start Module 2 until I say "go".
