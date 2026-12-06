# ClickForge — Plan (Module 0)

1. **Goal:** a pipeline that reads a local clone of `pallets/click` and produces **5 valid feature-development task packages** in **Harbor 0.25.x** format.
2. **Valid** means: nop check reward = **0.0** and oracle check reward = **1.0**, for each of the 5 tasks.
3. **Task type:** new features / behaviour changes only. No bug fixes. Features must not already exist upstream.
4. **Base:** one pinned release tag of `pallets/click`, recorded as a full 40-char commit hash. All existing tests must pass there.
5. **Pipeline:** pin commit → baseline pytest → LLM ideation (10+ ideas) → dedupe/filter → pick 5 diverse → generate package (solution patch, tests, instruction, Dockerfile, task.toml) → nop + oracle validation with retry (max 3) → mutation testing → report.
6. **Rules I will never break:** no invented results, no fake logs, no hand-edited rewards, no secrets in files, no network/credentials in tests.
7. **Automation first:** judges run everything in Docker from a clean clone via `make setup && make run`.
8. **Priority if time is short:** valid tasks first, then docs, then demo script, then mutation, then the optional dashboard.
9. **Still needed from the human:** (a) hackathon Google Doc text, (b) the official template in `template/`, (c) which LLM API key is available (name only), (d) Docker Desktop started.
10. **Env var:** exactly one LLM key is required, e.g. `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY` — to be confirmed in `.env.example`.
