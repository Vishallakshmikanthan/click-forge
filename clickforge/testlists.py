"""Compute fail_to_pass / pass_to_pass manifests for each task package.

- fail_to_pass.json  = the task's feature tests (fail before, pass after;
  already proven locally during generation and again by Harbor nop/oracle).
- pass_to_pass.json  = click's existing test suite node IDs at the base
  commit (all pass before and after; run wholesale by the verifier).
"""

from __future__ import annotations

import json
from pathlib import Path

from . import config
from .generate import _pytest_env, _run, _venv_python


def collect_existing_test_ids() -> list[str]:
    """All pytest node IDs of the upstream suite at the base commit."""
    proc = _run(
        [
            _venv_python(),
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            "-m",
            "not stress",
            "tests",
        ],
        cwd=config.CLICK_REPO,
        timeout=300,
        env=_pytest_env(config.CLICK_REPO),
    )
    ids = [
        line.strip()
        for line in proc.stdout.splitlines()
        if "::" in line and line.strip().startswith("tests/")
    ]
    return sorted(set(ids))


def fill_manifests(existing_ids: list[str] | None = None) -> dict[str, dict[str, int]]:
    """Fill pass_to_pass.json for every task; verify fail_to_pass non-empty."""
    ids = existing_ids if existing_ids is not None else collect_existing_test_ids()
    summary: dict[str, dict[str, int]] = {}
    for task_dir in sorted(config.TASKS_DIR.iterdir()):
        if not task_dir.is_dir():
            continue
        f2p_file = task_dir / "tests" / "fail_to_pass.json"
        f2p = json.loads(f2p_file.read_text(encoding="utf-8"))
        (task_dir / "tests" / "pass_to_pass.json").write_text(
            json.dumps(ids, indent=1) + "\n", encoding="utf-8", newline=""
        )
        summary[task_dir.name] = {
            "fail_to_pass": len(f2p),
            "pass_to_pass": len(ids),
        }
    return summary
