# Harbor 0.25.0 schema — confirmed from the installed package

Source of truth: `.venv/Lib/site-packages/harbor/` (models/task/, verifier/verifier.py,
agents/oracle.py, agents/nop.py, cli/template-task/). Confirmed 2026-12-06 on harbor 0.25.0.

## Task folder layout (schema_version = "1.4")

```
<task>/
├── instruction.md          # ONLY file shown to the evaluated agent
├── task.toml               # metadata + verifier/agent/environment config
├── environment/
│   └── Dockerfile          # the container the agent works in (WORKDIR /app)
├── solution/
│   └── solve.sh            # oracle agent uploads solution/ -> /solution, runs solve.sh
└── tests/
    └── test.sh             # verifier uploads tests/ -> /tests, runs test.sh
```

## Execution model (from verifier.py / oracle.py)

- **Oracle agent**: uploads `solution/` into the environment at `/solution`, runs
  `solve.sh` (as root), logs to `/logs/agent/oracle.txt`.
- **Nop agent**: does nothing; verifier still runs.
- **Verifier**: uploads `tests/` into the environment at `/tests`, runs `test.sh`,
  then reads the reward from `/logs/verifier/reward.txt` (a float; partial credit
  allowed) or `/logs/verifier/reward.json`. Missing/unparseable reward = error (null).
- **Verifier mode**: `shared` (default; tests run in the SAME container as the agent)
  or `separate` (tests/Dockerfile builds a second image). We use **shared** so the
  verifier sees the agent's edits in /app directly, with no network at test time.

## task.toml fields (from cli/template-task/task.toml)

- `schema_version = "1.4"`, `artifacts = []`
- `[task]` name, version, description, authors, keywords
- `[verifier]` timeout_sec, environment_mode ("shared" | "separate"), collect, [verifier.env]
- `[agent]` timeout_sec
- `[environment]` network_mode ("public"), build_timeout_sec, os ("linux"), mcp_servers
- `[solution.env]`

## ClickForge additions (per master prompt, not Harbor-native)

- `tests/fail_to_pass.json`, `tests/pass_to_pass.json` — SWE-bench style manifests
  computed by our pipeline (Module 5).
- Reward semantics implemented inside `test.sh` / `tests/run_tests.py`:
  0.0 if any regression (pass_to_pass) test fails, else share of feature
  (fail_to_pass) tests that pass.
- `task.toml [metadata]` carries `repo`, `base_commit` (40 chars), `license`.

## Differences from the master prompt's assumptions

- Master prompt's folder sketch matches Harbor 1.4 layout. ✔
- No native fail_to_pass/pass_to_pass in Harbor — they are our own manifest files.
- Reward is a float from reward.txt, so "share of feature tests" partial credit is
  natively supported.
