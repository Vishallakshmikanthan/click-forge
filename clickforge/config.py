"""Single source of truth for repo, base commit, model, and paths."""

from pathlib import Path

# --- Repository pin (Module 2; see evidence/baseline.json) ---
REPO_URL = "https://github.com/pallets/click"
BASE_TAG = "8.5.1"
BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"  # 40-char, tag 8.5.1
LICENSE = "BSD-3-Clause"

# --- LLM ---
LLM_PROVIDER = "gemini"
LLM_MODEL = "gemini-3.5-flash"
LLM_FALLBACK_MODEL = "gemini-3.5-flash-lite"
LLM_API_KEY_ENV = "GEMINI_API_KEY"
LLM_TEMPERATURE = 0.2

# --- Pipeline ---
TASK_COUNT = 5
IDEATION_COUNT = 14
MAX_TASK_RETRIES = 3
MUTANTS_PER_TASK = 4

# --- Paths (relative to project root) ---
ROOT = Path(__file__).resolve().parent.parent
WORK_DIR = ROOT / "work"
CLICK_REPO = WORK_DIR / "click"
TASKS_DIR = ROOT / "tasks"
EVIDENCE_DIR = ROOT / "evidence"
CACHE_DIR = ROOT / ".cache"
TEMPLATE_DIR = ROOT / "template"
