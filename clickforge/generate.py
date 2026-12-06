"""Turn one feature idea into a full Harbor task package.

Stages (per master prompt Module 4):
  A - Solution:    LLM implements the feature in a scratch clone; patch = git diff.
  B - Tests:       LLM writes pytest tests that fail before and pass after.
  C - Instruction: instruction.md from the idea + real behaviour of the patch.
  D - Environment: deterministic Dockerfile (click at base_commit + pytest).
  E - Metadata:    deterministic task.toml (repo, 40-char base_commit, license).

A fast local check (pristine vs patched, in the baseline venv) runs before any
Docker/Harbor work, so most failures are caught in seconds.
"""

from __future__ import annotations

import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import config
from .llm import complete_json

_SCRATCH_ROOT = config.WORK_DIR / "scratch"
_MAX_SOURCE_CHARS = 500_000

# ---------------------------------------------------------------- templates

_DOCKERFILE = """\
FROM python:3.12-slim

RUN apt-get update \\
    && apt-get install -y --no-install-recommends git \\
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest==9.2.0 pytest-json-ctrf==0.3.5

RUN git clone https://github.com/pallets/click /app \\
    && cd /app && git checkout {base_commit}
RUN pip install --no-cache-dir -e /app

WORKDIR /app
"""

_TASK_TOML = """\
schema_version = "1.4"
artifacts = ["/app"]

[task]
name = "clickforge/{slug}"
version = "1.0.0"
description = {description}
authors = [{{name = "ClickForge"}}]
keywords = [{keywords}]

[metadata]
repo = "{repo}"
base_commit = "{base_commit}"
license = "{license}"

[verifier]
timeout_sec = 900.0
environment_mode = "separate"
collect = []

[verifier.env]

[agent]
timeout_sec = 900.0

[environment]
network_mode = "public"
build_timeout_sec = 900.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
"""

_TESTS_DOCKERFILE = """\
FROM python:3.12-slim

RUN apt-get update \\
    && apt-get install -y --no-install-recommends git \\
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest==9.2.0 pytest-json-ctrf==0.3.5

# Pristine copy of the repo at the base commit: the regression suite runs
# from here so agent tampering with /app/tests cannot affect grading.
RUN git clone https://github.com/pallets/click /opt/click-base \\
    && cd /opt/click-base && git checkout {base_commit}

COPY . /tests/
WORKDIR /tests
"""

_SOLVE_SH = """\
#!/bin/bash
set -e
cd /app
git apply /solution/solution.patch
"""

_TEST_SH = """\
#!/bin/bash
mkdir -p /logs/verifier
python /tests/run_tests.py
"""

_RUN_TESTS = '''\
"""Verifier entrypoint (separate mode): computes the reward per the rules.

The agent's final /app is re-materialized in this verifier container at /app
(task.toml artifacts). The repo itself is NOT pip-installed here, so the
agent's code is imported via PYTHONPATH=/app/src. The regression suite runs
from a pristine copy of the repo baked into this image (/opt/click-base),
so agent edits to /app/tests cannot affect grading.

Reward = 0.0 if any regression test fails, otherwise the share of
feature tests that pass (1.0 when all feature tests pass).
"""

import json
import os
import subprocess
import sys
from pathlib import Path

BASE_COMMIT = {base_commit!r}
FEATURE_TESTS = "/tests/test_feature.py"
PRISTINE_TESTS = "/opt/click-base/tests"
LOGS = Path("/logs/verifier")


def run_pytest(args, ctrf_path):
    env = dict(os.environ)
    env["PYTHONPATH"] = "/app/src"
    cmd = [
        sys.executable, "-m", "pytest", "-q",
        "--ctrf", str(ctrf_path), "-p", "no:cacheprovider",
    ] + args
    proc = subprocess.run(cmd, cwd="/app", capture_output=True, text=True, env=env)
    (LOGS / (ctrf_path.stem + ".log")).write_text(
        proc.stdout + "\\n" + proc.stderr
    )
    return proc


def ctrf_counts(ctrf_path):
    data = json.loads(ctrf_path.read_text())
    summary = data["results"]["summary"]
    tests = data["results"]["tests"]
    failed = [t["name"] for t in tests if t["status"] == "failed"]
    return summary.get("passed", 0), summary.get("failed", 0), failed


def main():
    feature = run_pytest([FEATURE_TESTS], LOGS / "feature_ctrf.json")
    regression = run_pytest([PRISTINE_TESTS, "-m", "not stress"],
                            LOGS / "regression_ctrf.json")

    f_passed, f_failed, f_failed_names = ctrf_counts(LOGS / "feature_ctrf.json")
    r_passed, r_failed, r_failed_names = ctrf_counts(LOGS / "regression_ctrf.json")

    total = f_passed + f_failed
    reward = 0.0
    if r_failed == 0 and total > 0:
        reward = f_passed / total

    report = {{
        "feature_passed": f_passed,
        "feature_failed": f_failed,
        "feature_failed_names": f_failed_names,
        "regression_passed": r_passed,
        "regression_failed": r_failed,
        "regression_failed_names": r_failed_names[:20],
        "reward": reward,
    }}
    (LOGS / "report.json").write_text(json.dumps(report, indent=2))
    (LOGS / "reward.txt").write_text(str(reward))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
'''


# ---------------------------------------------------------------- datatypes


@dataclass
class GeneratedTask:
    """Paths and artifacts of one generated task package."""

    slug: str
    task_dir: Path
    idea: dict[str, Any]
    patch: str = ""
    test_files: dict[str, str] = field(default_factory=dict)
    instruction: str = ""
    feature_test_ids: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- helpers


def task_slug(index: int, idea: dict[str, Any]) -> str:
    """tasks/ folder name, e.g. task_01_command-group-aliases."""
    return f"task_{index:02d}_{idea['id']}"


def _run(
    cmd: list[str],
    cwd: Path | None = None,
    timeout: int = 600,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env
    )


def _force_rmtree(path: Path) -> None:
    """rmtree that also clears read-only bits (Windows .git pack files)."""
    def _onexc(func, p, exc_info):
        os.chmod(p, 0o666)
        func(p)

    shutil.rmtree(path, onexc=_onexc)


def make_scratch(idea_id: str) -> Path:
    """Fresh local clone of the pinned repo at the base commit."""
    dest = _SCRATCH_ROOT / idea_id
    if dest.exists():
        _force_rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _run(["git", "clone", "--quiet", str(config.CLICK_REPO), str(dest)])
    _run(["git", "checkout", "--quiet", config.BASE_COMMIT], cwd=dest)
    head = _run(["git", "rev-parse", "HEAD"], cwd=dest).stdout.strip()
    if head != config.BASE_COMMIT:
        raise RuntimeError(f"scratch checkout mismatch: {head}")
    return dest


def read_sources(idea: dict[str, Any]) -> str:
    """Full content of the idea's affected files (capped), for LLM context."""
    chunks: list[str] = []
    total = 0
    for rel in idea.get("affected_files", []):
        path = config.CLICK_REPO / rel
        if not path.is_file() or path.suffix != ".py":
            continue
        text = path.read_text(encoding="utf-8")
        if total + len(text) > _MAX_SOURCE_CHARS:
            chunks.append(f"# {rel}: OMITTED (size cap)")
            continue
        total += len(text)
        chunks.append(f"=== FILE: {rel} ===\n{text}")
    return "\n\n".join(chunks)


def _pytest_env(scratch: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(scratch / "src")
    env.pop("PYTEST_ADDOPTS", None)
    return env


def _venv_python() -> str:
    python = config.WORK_DIR / "click-venv" / "Scripts" / "python.exe"
    return str(python) if python.exists() else sys.executable


def run_feature_tests(scratch: Path, test_dir: Path) -> subprocess.CompletedProcess[str]:
    """Run the feature tests against the scratch checkout (not installed click)."""
    return _run(
        [_venv_python(), "-m", "pytest", "-q", "-p", "no:cacheprovider", str(test_dir)],
        cwd=scratch,
        timeout=300,
        env=_pytest_env(scratch),
    )


def run_existing_suite(scratch: Path) -> subprocess.CompletedProcess[str]:
    """Run click's own test suite in the scratch checkout."""
    return _run(
        [_venv_python(), "-m", "pytest", "-q", "-p", "no:cacheprovider",
         "-m", "not stress", "tests"],
        cwd=scratch,
        timeout=600,
        env=_pytest_env(scratch),
    )


# ---------------------------------------------------------------- stage A


_SOLUTION_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "files": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "path": {"type": "STRING"},
                    "action": {"type": "STRING", "enum": ["create", "edit"]},
                    "content": {"type": "STRING"},
                    "edits": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "find": {"type": "STRING"},
                                "replace": {"type": "STRING"},
                            },
                            "required": ["find", "replace"],
                        },
                    },
                },
                "required": ["path", "action"],
            },
        }
    },
    "required": ["files"],
}


def _solution_prompt(idea: dict[str, Any], sources: str, error: str | None) -> str:
    retry = f"\n\nThe previous attempt failed to apply:\n{error}\nFix it." if error else ""
    return f"""Implement this NEW feature in the pallets/click repository \
(version {config.BASE_TAG}, base commit {config.BASE_COMMIT}).

IDEA:
{json.dumps(idea, indent=2)}

RELEVANT SOURCE FILES:
{sources}

Rules:
- Touch ONLY source files under src/click/. NEVER touch tests/ or docs/.
- Keep the style of the codebase. Update __all__ / src/click/__init__.py exports \
if you add public API.
- The feature must work exactly as the idea describes.

Return JSON: {{"files": [...]}} where each entry is either
- {{"path": "src/click/newmodule.py", "action": "create", "content": "<full file>"}} for NEW files, or
- {{"path": "src/click/existing.py", "action": "edit", "edits": [{{"find": "<exact snippet>", "replace": "<new snippet>"}}, ...]}} for EXISTING files.

For "edit" entries: each "find" must be an EXACT, verbatim snippet copied from \
the source above (including indentation and newlines) and must occur EXACTLY \
ONCE in that file - include enough surrounding context lines to make it \
unique. Keep each find snippet small (5-30 lines) and prefer several precise \
edits over one giant one. Return ONLY the JSON.{retry}"""


def _apply_solution(scratch: Path, files: list[dict[str, Any]]) -> tuple[bool, str]:
    """Apply LLM-produced edits (create files / find-replace). (ok, error)."""
    for entry in files:
        rel = entry["path"]
        if not rel.startswith("src/click/"):
            return False, f"refusing to touch non-source path: {rel}"
        target = scratch / rel
        if entry["action"] == "create":
            if target.exists():
                return False, f"create target already exists: {rel}"
            target.write_text(entry.get("content", ""), encoding="utf-8")
            continue
        if not target.exists():
            return False, f"edit target does not exist: {rel}"
        text = target.read_text(encoding="utf-8")
        for i, edit in enumerate(entry.get("edits", []), 1):
            find, replace = edit.get("find", ""), edit.get("replace", "")
            count = text.count(find)
            if count == 0:
                return False, (
                    f"{rel} edit {i}: 'find' NOT FOUND. The closest matching "
                    f"real code in the file is shown below - copy it VERBATIM "
                    f"as your find string:\n---\n"
                    f"{_closest_match(text, find)}\n---"
                )
            if count > 1:
                return False, (
                    f"{rel} edit {i}: 'find' occurs {count} times (must be "
                    f"exactly 1). Add more surrounding context lines. "
                    f"First 120 chars: {find[:120]!r}"
                )
            text = text.replace(find, replace)
        target.write_text(text, encoding="utf-8")
    return True, ""


def _closest_match(text: str, find: str, max_lines: int = 40) -> str:
    """Best-effort real code region resembling the failed find string."""
    find_lines = find.splitlines()
    n = max(1, len(find_lines))
    text_lines = text.splitlines()
    best_ratio, best_start = 0.0, 0
    for start in range(0, max(1, len(text_lines) - n + 1)):
        window = text_lines[start : start + n]
        ratio = difflib.SequenceMatcher(None, find_lines, window).ratio()
        if ratio > best_ratio:
            best_ratio, best_start = ratio, start
    end = min(len(text_lines), best_start + n + 4)
    return "\n".join(text_lines[best_start:end][:max_lines])


def _scratch_diff(scratch: Path) -> str:
    _run(["git", "add", "-A"], cwd=scratch)
    return _run(["git", "diff", "--cached"], cwd=scratch).stdout


def _scratch_reset(scratch: Path) -> None:
    _run(["git", "reset", "--hard", config.BASE_COMMIT], cwd=scratch)
    _run(["git", "clean", "-fdq", "-e", "_feature_tests"], cwd=scratch)


def stage_solution(
    idea: dict[str, Any], scratch: Path, max_attempts: int = 3
) -> tuple[str, list[str]]:
    """Stage A: implement feature, return (patch_text, attempt_logs)."""
    sources = read_sources(idea)
    error: str | None = None
    logs: list[str] = []
    for attempt in range(1, max_attempts + 1):
        result = complete_json(_solution_prompt(idea, sources, error), _SOLUTION_SCHEMA)
        _scratch_reset(scratch)
        ok, error = _apply_solution(scratch, result.get("files", []))
        logs.append(f"solution attempt {attempt}: {'ok' if ok else error}")
        if ok and _scratch_diff(scratch).strip():
            patch = _scratch_diff(scratch)
            return patch, logs
        error = error or "empty patch produced"
    raise RuntimeError(f"solution stage failed: {logs[-1]}")


# ---------------------------------------------------------------- stage B


_TESTS_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "test_files": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "path": {"type": "STRING"},
                    "content": {"type": "STRING"},
                },
                "required": ["path", "content"],
            },
        }
    },
    "required": ["test_files"],
}


def _tests_prompt(
    idea: dict[str, Any], patch: str, error: str | None
) -> str:
    retry = (
        f"\n\nThe previous test attempt failed. Test run output:\n{error}\n"
        "Fix the tests (they must FAIL on the unpatched repo and PASS with the patch)."
        if error
        else ""
    )
    return f"""Write pytest tests for a NEW click feature. The tests run against \
a checkout of pallets/click at base commit {config.BASE_COMMIT} with and \
without this solution patch applied.

IDEA:
{json.dumps(idea, indent=2)}

SOLUTION PATCH (for your reference only - never mention it in tests):
{patch[:20000]}

Rules:
- Use click.testing.CliRunner for CLI behaviour; plain asserts for API units.
- Cover EVERY behaviour in behaviours_to_test, plus edge cases (defaults, \
invalid input, interaction with existing features).
- CRITICAL: use ONLY the public APIs, function/parameter names and keyword \
arguments that literally appear in the SOLUTION PATCH below or that already \
exist in click {config.BASE_TAG}. Do NOT invent parameters, methods or keyword arguments \
that are not in the patch. If the patch adds `Group(aliases=...)`, test that \
exact name - not a variant.
- Deterministic: no network, no time, no randomness.
- The tests MUST FAIL on the unpatched repo and PASS after the patch.
- Do not import or reference the solution patch; test public behaviour only.

Return JSON: {{"test_files": [{{"path": "test_feature.py", "content": "..."}}]}} \
- exactly ONE file named test_feature.py. Return ONLY the JSON.{retry}"""


def _write_test_dir(scratch: Path, test_files: dict[str, str]) -> Path:
    test_dir = scratch / "_feature_tests"
    if test_dir.exists():
        shutil.rmtree(test_dir)
    test_dir.mkdir()
    for name, content in test_files.items():
        (test_dir / Path(name).name).write_text(content, encoding="utf-8")
    return test_dir


def stage_tests(
    idea: dict[str, Any],
    scratch: Path,
    patch: str,
    max_attempts: int = 5,
) -> tuple[dict[str, str], list[str], list[str]]:
    """Stage B: tests that fail pre-patch and pass post-patch.

    Returns (test_files, feature_test_ids, attempt_logs).
    """
    error: str | None = None
    logs: list[str] = []
    for attempt in range(1, max_attempts + 1):
        result = complete_json(_tests_prompt(idea, patch, error), _TESTS_SCHEMA)
        test_files = {
            Path(t["path"]).name: t["content"] for t in result.get("test_files", [])
        }
        if "test_feature.py" not in test_files:
            if len(test_files) == 1:
                test_files = {"test_feature.py": next(iter(test_files.values()))}
            elif len(test_files) > 1:
                merged = "\n\n".join(test_files[k] for k in sorted(test_files))
                test_files = {"test_feature.py": merged}
            else:
                error = "no test files returned"
                logs.append(f"tests attempt {attempt}: {error}")
                continue
        test_dir = _write_test_dir(scratch, test_files)

        _scratch_reset(scratch)  # pristine: must FAIL
        pre = run_feature_tests(scratch, test_dir)
        pre_fail = pre.returncode != 0

        _apply_patch_text(scratch, patch)  # patched: must PASS
        post = run_feature_tests(scratch, test_dir)
        suite = run_existing_suite(scratch)
        _scratch_reset(scratch)

        ids = _collect_test_ids(scratch, test_dir)
        state = (
            f"pre_rc={pre.returncode} post_rc={post.returncode} "
            f"suite_rc={suite.returncode}"
        )
        logs.append(f"tests attempt {attempt}: {state}")
        if pre_fail and post.returncode == 0 and suite.returncode == 0:
            return test_files, ids, logs
        error = (
            f"PRE-PATCH (must fail, rc={pre.returncode}):\n{pre.stdout[-1500:]}\n"
            f"POST-PATCH (must pass, rc={post.returncode}):\n{post.stdout[-1500:]}\n"
            f"EXISTING SUITE (must pass, rc={suite.returncode}):\n"
            f"{suite.stdout[-1500:]}"
        )
    raise RuntimeError(f"test stage failed: {logs[-1]}")


def _apply_patch_text(scratch: Path, patch: str) -> None:
    with tempfile.NamedTemporaryFile(
        "w", suffix=".patch", delete=False, encoding="utf-8"
    ) as fh:
        fh.write(patch)
        path = fh.name
    proc = _run(["git", "apply", "--whitespace=fix", path], cwd=scratch)
    if proc.returncode != 0:
        raise RuntimeError(f"failed to re-apply own patch: {proc.stderr[:400]}")


def _collect_test_ids(scratch: Path, test_dir: Path) -> list[str]:
    proc = _run(
        [_venv_python(), "-m", "pytest", "--collect-only", "-q",
         "-p", "no:cacheprovider", str(test_dir)],
        cwd=scratch,
        timeout=120,
        env=_pytest_env(scratch),
    )
    ids = []
    for line in proc.stdout.splitlines():
        line = line.strip().replace("\\", "/")
        marker = "test_feature.py::"
        if marker in line:
            ids.append(marker + line.split(marker, 1)[1])
    return sorted(set(ids))


# ---------------------------------------------------------------- stage C


def stage_instruction(
    idea: dict[str, Any], patch: str, test_files: dict[str, str]
) -> str:
    """Stage C: instruction.md from the idea and the patch's real behaviour."""
    tests_joined = "\n\n".join(test_files.values())
    prompt = f"""Write instruction.md for an AI engineer tasked with implementing \
a NEW feature in the pallets/click repository (version {config.BASE_TAG}).

IDEA:
{json.dumps(idea, indent=2)}

REAL IMPLEMENTATION BEHAVIOUR (diff, for your understanding only):
{patch[:20000]}

TESTS THAT WILL JUDGE THE WORK (for completeness checking only):
{tests_joined[:20000]}

Rules for instruction.md:
- Self-contained: another engineer can implement the feature with NO other file.
- State exact public behaviour: function/class names, signatures, CLI flags, \
defaults, error messages and types, and every edge case the tests check.
- Do NOT mention tests, the solution, the patch, or this pipeline.
- Do NOT leak code from the patch; describe behaviour, not implementation.
- Markdown, with a short intro and a precise spec. 40-120 lines.

Return JSON: {{"instruction": "<markdown>"}}"""
    schema = {
        "type": "OBJECT",
        "properties": {"instruction": {"type": "STRING"}},
        "required": ["instruction"],
    }
    return complete_json(prompt, schema)["instruction"]


# ---------------------------------------------------------------- stages D+E


def _write_lf(path: Path, text: str) -> None:
    """Write text with LF line endings (package files run inside Linux)."""
    path.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="")


def write_package(gen: GeneratedTask, index: int) -> Path:
    """Stages D+E: write the deterministic package files to tasks/<slug>."""
    task_dir = config.TASKS_DIR / gen.slug
    if task_dir.exists():
        _force_rmtree(task_dir)
    (task_dir / "solution").mkdir(parents=True)
    (task_dir / "tests").mkdir()
    (task_dir / "environment").mkdir()

    _write_lf(task_dir / "instruction.md", gen.instruction)
    _write_lf(task_dir / "solution" / "solve.sh", _SOLVE_SH)
    _write_lf(task_dir / "solution" / "solution.patch", gen.patch)
    _write_lf(
        task_dir / "environment" / "Dockerfile",
        _DOCKERFILE.format(base_commit=config.BASE_COMMIT),
    )
    _write_lf(
        task_dir / "tests" / "Dockerfile",
        _TESTS_DOCKERFILE.format(base_commit=config.BASE_COMMIT),
    )
    _write_lf(task_dir / "tests" / "test.sh", _TEST_SH)
    _write_lf(
        task_dir / "tests" / "run_tests.py",
        _RUN_TESTS.format(base_commit=config.BASE_COMMIT),
    )
    for name, content in gen.test_files.items():
        _write_lf(task_dir / "tests" / name, content)

    _write_lf(
        task_dir / "tests" / "fail_to_pass.json",
        json.dumps(gen.feature_test_ids, indent=2) + "\n",
    )
    _write_lf(
        task_dir / "tests" / "pass_to_pass.json",
        "[]\n",  # filled by Module 5 (testlists.py)
    )

    description = json.dumps(str(gen.idea.get("title", gen.slug)))
    keywords = ", ".join(
        json.dumps(k) for k in [gen.idea.get("category", "feature"), "click", "clickforge"]
    )
    (task_dir / "task.toml").write_text(
        _TASK_TOML.format(
            slug=gen.slug,
            description=description,
            keywords=keywords,
            repo=config.REPO_URL,
            base_commit=config.BASE_COMMIT,
            license=config.LICENSE,
        ),
        encoding="utf-8",
    )
    return task_dir


# ---------------------------------------------------------------- driver


def generate_one(idea: dict[str, Any], index: int) -> GeneratedTask:
    """Run stages A-E for one idea and write the package."""
    slug = task_slug(index, idea)
    scratch = make_scratch(idea["id"])
    patch, sol_logs = stage_solution(idea, scratch)
    test_files, test_ids, test_logs = stage_tests(idea, scratch, patch)
    instruction = stage_instruction(idea, patch, test_files)
    gen = GeneratedTask(
        slug=slug,
        task_dir=config.TASKS_DIR / slug,
        idea=idea,
        patch=patch,
        test_files=test_files,
        instruction=instruction,
        feature_test_ids=test_ids,
    )
    write_package(gen, index)
    _write_attempt_log(gen, sol_logs + test_logs)
    return gen


def _write_attempt_log(gen: GeneratedTask, logs: list[str]) -> None:
    ev = config.EVIDENCE_DIR / gen.slug
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "generate_attempts.json").write_text(
        json.dumps(logs, indent=2), encoding="utf-8"
    )
