# ClickForge demo script (~4 minutes)

1. **(20 s) The problem.** "Benchmarks like SWE-bench need feature-development
   tasks. Writing them by hand doesn't scale. ClickForge is a task factory: it
   reads the pallets/click repo and forges valid Harbor task packages
   automatically."
2. **(30 s) Architecture.** Show the repo tree: `clickforge/` modules
   (config, llm, ideate, dedupe, generate, testlists, validate, cli),
   `tasks/`, `evidence/`.
3. **(60 s) Live pipeline.** Run `clickforge report` and open
   `evidence/ideas_final.json` — "14 ideas were proposed, filtered against
   upstream main, judged by the LLM with citations, 5 most diverse kept."
4. **(60 s) One task.** Open `tasks/task_01_command-group-aliases/`:
   `instruction.md` (the only file the evaluated AI sees),
   `solution/solution.patch`, `tests/test_feature.py`, `task.toml`
   (point at the 40-char base_commit).
5. **(45 s) Proof.** Open `evidence/task_01_command-group-aliases/validation.json`
   and `evidence/task_04_context-exit-code-map/validation.json`:
   **nop = 0.0, oracle = 1.0**, and show the Harbor run logs next to them.
6. **(30 s) Honesty.** Open `evidence/failures.md`: "three ideas failed the
   pre-checks; they were dropped and replaced — everything is logged."
7. **(15 s) Reproduce.** "A judge runs: `pip install -e .`, set GEMINI_API_KEY,
   `clickforge validate` — Harbor re-runs nop and oracle in Docker."
