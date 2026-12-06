"""Validate task packages: structure check + Harbor nop/oracle runs.

A task is valid only if nop reward == 0.0 and oracle reward == 1.0.
All raw logs and parsed rewards are saved under evidence/<task>/.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import config

_HEX40 = re.compile(r"^[0-9a-f]{40}$")

_REQUIRED = [
    "instruction.md",
    "solution/solve.sh",
    "solution/solution.patch",
    "tests/test.sh",
    "tests/Dockerfile",
    "tests/run_tests.py",
    "tests/test_feature.py",
    "tests/fail_to_pass.json",
    "tests/pass_to_pass.json",
    "environment/Dockerfile",
    "task.toml",
]


def structure_check(task_dir: Path) -> list[str]:
    """Return a list of structural problems (empty list = OK)."""
    problems: list[str] = []
    for rel in _REQUIRED:
        if not (task_dir / rel).is_file():
            problems.append(f"missing {rel}")
    if problems:
        return problems

    toml_path = task_dir / "task.toml"
    try:
        import tomllib

        data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    except Exception as exc:
        problems.append(f"task.toml does not parse: {exc}")
        return problems

    meta = data.get("metadata", {})
    commit = str(meta.get("base_commit", ""))
    if not _HEX40.match(commit):
        problems.append(f"base_commit is not a 40-char lowercase hex: {commit!r}")
    if meta.get("repo") != config.REPO_URL:
        problems.append(f"repo mismatch: {meta.get('repo')!r}")
    if not meta.get("license"):
        problems.append("license missing in task.toml metadata")

    patch = (task_dir / "solution" / "solution.patch").read_text(encoding="utf-8")
    touched = re.findall(r"^\+\+\+ b/(.+)$", patch, flags=re.MULTILINE)
    if not touched:
        problems.append("solution.patch has no file hunks")
    for path in touched:
        if not path.startswith("src/click/"):
            problems.append(f"patch touches non-source file: {path}")

    for name in ("fail_to_pass.json", "pass_to_pass.json"):
        try:
            json.loads((task_dir / "tests" / name).read_text(encoding="utf-8"))
        except Exception as exc:
            problems.append(f"{name} is not valid JSON: {exc}")

    instruction = (task_dir / "instruction.md").read_text(encoding="utf-8")
    for leak in ("solution.patch", "test_feature.py", "fail_to_pass", "pass_to_pass"):
        if leak in instruction:
            problems.append(f"instruction.md leaks {leak!r}")
    if len(instruction.strip()) < 400:
        problems.append("instruction.md looks too short to be self-contained")
    return problems


@dataclass
class HarborResult:
    """Outcome of one harbor run."""

    agent: str
    reward: float | None
    job_dir: Path
    duration_sec: float
    raw: dict[str, Any]


def _harbor_exe() -> str:
    exe = config.ROOT / ".venv" / "Scripts" / "harbor.exe"
    return str(exe) if exe.exists() else "harbor"


def _parse_reward(job_dir: Path, agent: str) -> float | None:
    """Read reward from result.json; None if the trial errored/crashed."""
    result_file = job_dir / "result.json"
    if not result_file.is_file():
        return None
    data = json.loads(result_file.read_text(encoding="utf-8"))
    evals = data.get("stats", {}).get("evals", {})
    for eval_stats in evals.values():
        if eval_stats.get("n_errors", 0) > 0:
            return None
        rewards = eval_stats.get("reward_stats", {}).get("reward", {})
        if rewards:
            values = [float(k) for k in rewards]
            return values[0] if len(values) == 1 else sum(values) / len(values)
    return None


def run_harbor(task_dir: Path, agent: str, out_parent: Path) -> HarborResult:
    """Run `harbor run -p <task> -a <agent> -k 1 -y` and parse the reward."""
    out_parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    proc = subprocess.run(
        [
            _harbor_exe(),
            "run",
            "-p",
            str(task_dir),
            "-a",
            agent,
            "-k",
            "1",
            "-o",
            str(out_parent),
            "-y",
            "-q",
        ],
        capture_output=True,
        text=True,
        timeout=3600,
        cwd=config.ROOT,
    )
    duration = time.time() - start
    # Newest job dir created during this run.
    job_dirs = sorted(out_parent.glob("*"), key=lambda p: p.stat().st_mtime)
    job_dir = job_dirs[-1] if job_dirs else out_parent
    reward = _parse_reward(job_dir, agent)
    result = HarborResult(agent, reward, job_dir, duration, {})
    raw_path = job_dir / "result.json"
    if raw_path.is_file():
        result.raw = json.loads(raw_path.read_text(encoding="utf-8"))
    (out_parent / f"last_{agent}_stdout.log").write_text(
        proc.stdout + "\n" + proc.stderr, encoding="utf-8"
    )
    return result
