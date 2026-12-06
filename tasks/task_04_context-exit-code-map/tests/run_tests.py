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

BASE_COMMIT = 'cf19179e8e2fd54c601378cec9e0d21bb12b6fb1'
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
        proc.stdout + "\n" + proc.stderr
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

    report = {
        "feature_passed": f_passed,
        "feature_failed": f_failed,
        "feature_failed_names": f_failed_names,
        "regression_passed": r_passed,
        "regression_failed": r_failed,
        "regression_failed_names": r_failed_names[:20],
        "reward": reward,
    }
    (LOGS / "report.json").write_text(json.dumps(report, indent=2))
    (LOGS / "reward.txt").write_text(str(reward))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
