"""clickforge CLI: `clickforge run|validate|mutate|report`.

The run is resumable: LLM responses are cached in .cache/, and tasks whose
evidence/<task>/validation.json already shows nop=0.0 and oracle=1.0 are
skipped on reruns.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import config


def _log(msg: str) -> None:
    from datetime import datetime

    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    print(line, flush=True)
    config.EVIDENCE_DIR.mkdir(exist_ok=True)
    with open(config.EVIDENCE_DIR / "run.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _selected_ideas() -> list[dict]:
    final = config.EVIDENCE_DIR / "ideas_final.json"
    selected = config.EVIDENCE_DIR / "ideas_selected.json"
    path = final if final.exists() else selected
    return json.loads(path.read_text(encoding="utf-8"))


def _is_valid(slug: str) -> bool:
    f = config.EVIDENCE_DIR / slug / "validation.json"
    return f.exists() and json.loads(f.read_text()).get("valid") is True


def cmd_run(count: int) -> int:
    """Full pipeline: ideate -> filter -> generate -> validate -> report."""
    from .dedupe import filter_and_select
    from .generate import generate_one
    from .ideate import ideate, save_ideas

    ideas_path = config.EVIDENCE_DIR / "ideas_final.json"
    if not ideas_path.exists():
        _log("ideation: asking LLM for ideas")
        ideas = ideate()
        save_ideas(ideas, "ideas_all.json")
        selected, dropped = filter_and_select(ideas)
        save_ideas(selected, "ideas_selected.json")
        save_ideas(dropped, "ideas_dropped.json")

    ideas = _selected_ideas()[:count]
    _log(f"selected {len(ideas)} ideas")

    from .validate import run_harbor, structure_check

    for index, idea in enumerate(ideas, 1):
        slug = f"task_{index:02d}_{idea['id']}"
        if _is_valid(slug):
            _log(f"{slug}: already valid, skipping")
            continue
        try:
            _log(f"{slug}: generating")
            gen = generate_one(idea, index)
        except Exception as exc:
            _log(f"{slug}: GENERATION FAILED: {exc}")
            continue
        problems = structure_check(gen.task_dir)
        if problems:
            _log(f"{slug}: structure problems: {problems}")
            continue
        ev = config.EVIDENCE_DIR / slug
        ev.mkdir(parents=True, exist_ok=True)
        summary: dict = {"task": slug}
        for agent in ("nop", "oracle"):
            _log(f"{slug}: harbor {agent}")
            res = run_harbor(gen.task_dir, agent, ev / "runs")
            summary[agent] = {"reward": res.reward, "duration_sec": round(res.duration_sec, 1)}
            (ev / f"{agent}_result.json").write_text(json.dumps(res.raw, indent=2))
        summary["valid"] = (
            summary["nop"]["reward"] == 0.0 and summary["oracle"]["reward"] == 1.0
        )
        (ev / "validation.json").write_text(json.dumps(summary, indent=2))
        _log(f"{slug}: valid={summary['valid']} rewards={summary}")
    return cmd_report()


def cmd_validate() -> int:
    """Re-run nop + oracle for every task folder under tasks/."""
    from .validate import run_harbor, structure_check

    for task_dir in sorted(config.TASKS_DIR.iterdir()):
        if not task_dir.is_dir():
            continue
        slug = task_dir.name
        problems = structure_check(task_dir)
        if problems:
            _log(f"{slug}: structure problems: {problems}")
            continue
        ev = config.EVIDENCE_DIR / slug
        ev.mkdir(parents=True, exist_ok=True)
        summary = {"task": slug}
        for agent in ("nop", "oracle"):
            _log(f"{slug}: harbor {agent}")
            res = run_harbor(task_dir, agent, ev / "runs")
            summary[agent] = {"reward": res.reward, "duration_sec": round(res.duration_sec, 1)}
            (ev / f"{agent}_result.json").write_text(json.dumps(res.raw, indent=2))
        summary["valid"] = (
            summary["nop"]["reward"] == 0.0 and summary["oracle"]["reward"] == 1.0
        )
        (ev / "validation.json").write_text(json.dumps(summary, indent=2))
        _log(f"{slug}: valid={summary['valid']}")
    return cmd_report()


def cmd_report() -> int:
    """Aggregate evidence/*/validation.json into evidence/summary.json."""
    rows = []
    for f in sorted(config.EVIDENCE_DIR.glob("task_*/validation.json")):
        rows.append(json.loads(f.read_text(encoding="utf-8")))
    summary = {
        "base_commit": config.BASE_COMMIT,
        "base_tag": config.BASE_TAG,
        "llm_model": config.LLM_MODEL,
        "tasks": rows,
        "n_valid": sum(1 for r in rows if r.get("valid")),
    }
    (config.EVIDENCE_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("\n=== ClickForge summary ===")
    for r in rows:
        print(
            f"  {r['task']}: nop={r.get('nop', {}).get('reward')} "
            f"oracle={r.get('oracle', {}).get('reward')} valid={r.get('valid')}"
        )
    print(f"valid tasks: {summary['n_valid']}/{len(rows)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clickforge")
    sub = parser.add_subparsers(dest="command", required=True)
    p_run = sub.add_parser("run", help="full pipeline")
    p_run.add_argument("--count", type=int, default=config.TASK_COUNT)
    sub.add_parser("validate", help="nop+oracle on tasks/")
    sub.add_parser("report", help="write evidence/summary.json")
    args = parser.parse_args(argv)

    if args.command == "run":
        return cmd_run(args.count)
    if args.command == "validate":
        return cmd_validate()
    return cmd_report()


if __name__ == "__main__":
    sys.exit(main())
