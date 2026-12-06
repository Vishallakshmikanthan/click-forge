"""Filter ideas: drop duplicates, upstream-existing, unsafe, and mis-sized.

Then pick the 5 most different ideas, spread across at least 4 categories.
Every decision is recorded with a reason for evidence.
"""

from __future__ import annotations

import re
import subprocess
from typing import Any

from . import config
from .llm import complete_json

_BAD_WORDS = re.compile(
    r"\b(bug|fix|crash|regression|broken|incorrect|wrong|error when|"
    r"network|internet|http|api key|credential|token|secret)\b",
    re.IGNORECASE,
)
_MIN_LINES = 5
_MAX_LINES = 150


def _git_grep_upstream(keyword: str) -> list[str]:
    """Search upstream main (source, docs, changelog) for a keyword.

    Returns file paths like ``src/click/core.py`` (rev prefix stripped).
    """
    try:
        out = subprocess.run(
            [
                "git",
                "-C",
                str(config.CLICK_REPO),
                "grep",
                "-i",
                "-l",
                keyword,
                "origin/main",
                "--",
                "src",
                "docs",
                "CHANGES.rst",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        return []
    if out.returncode != 0:
        return []
    prefix = "origin/main:"
    return [
        line[len(prefix):] if line.startswith(prefix) else line
        for line in out.stdout.splitlines()
        if line.strip()
    ]


def _new_identifiers(idea: dict[str, Any]) -> list[str]:
    """New public names from the API change (CLI flags and new functions).

    Only ``--flags`` and ``def name`` are decisive signals; loose ``name =``
    patterns match type annotations like ``bool = False`` and cause false
    "exists upstream" drops, so they are deliberately excluded.
    """
    text = idea.get("public_api_change", "")
    flags = re.findall(r"--[a-z0-9][a-z0-9-]+", text)
    defs = [
        d
        for d in re.findall(r"def\s+([a-z_][a-z0-9_]*)", text)
        if not (d.startswith("__") and d.endswith("__"))
    ]
    seen: list[str] = []
    for ident in flags + defs:
        if ident not in seen:
            seen.append(ident)
    return seen[:6]


def rule_based_filter(
    ideas: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Cheap local filters. Returns (kept, dropped-with-reasons)."""
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for idea in ideas:
        text = json_safe_text(idea)
        size = idea.get("estimated_changed_lines", 0) or 0
        if _BAD_WORDS.search(text):
            idea["_drop_reason"] = "bug-fix-like or network/credential wording"
        elif size and size < _MIN_LINES:
            idea["_drop_reason"] = f"too tiny ({size} lines)"
        elif size > _MAX_LINES:
            idea["_drop_reason"] = f"too large ({size} lines)"
        else:
            kept.append(idea)
            continue
        dropped.append(idea)
    return kept, dropped


def json_safe_text(idea: dict[str, Any]) -> str:
    """All human-readable fields of an idea as one string."""
    parts = [
        str(idea.get("title", "")),
        str(idea.get("summary", "")),
        str(idea.get("public_api_change", "")),
        " ".join(map(str, idea.get("behaviours_to_test", []))),
    ]
    return " ".join(parts)


def keyword_upstream_check(
    ideas: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Drop ideas whose NEW public identifiers already exist upstream."""
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for idea in ideas:
        hits: list[str] = []
        for ident in _new_identifiers(idea):
            hits.extend(f"{ident} -> {p}" for p in _git_grep_upstream(ident))
        src_hits = sorted({h for h in hits if "src/" in h})
        if src_hits:
            idea["_drop_reason"] = f"likely exists upstream: {src_hits[:3]}"
            dropped.append(idea)
        else:
            idea["_keyword_hits"] = sorted(set(hits))[:5]
            kept.append(idea)
    return kept, dropped


def llm_judge(ideas: list[dict[str, Any]]) -> dict[str, str]:
    """Ask the LLM to judge each idea; returns {id: 'keep' or drop reason}.

    Judges three things at once: duplicate-of-another-idea,
    already-exists-upstream, and feasibility as a self-contained task.
    """
    if not ideas:
        return {}
    compact = [
        {
            "id": i["id"],
            "title": i["title"],
            "summary": i["summary"],
            "public_api_change": i["public_api_change"],
            "category": i["category"],
        }
        for i in ideas
    ]
    prompt = f"""You are reviewing proposed NEW features for the Python \
library click (version {config.BASE_TAG}). For EACH idea decide KEEP or DROP.

DROP an idea only if ANY is clearly true:
- It duplicates another idea in the list in BEHAVIOUR (not just wording).
- It already exists in modern click. For this reason you MUST name the exact \
existing click API (class, function, or parameter) that provides the same \
capability, e.g. "click.Option(envvar=...)" or "click.Choice(case_sensitive=...)". \
Generic areas like "help formatting exists" are NOT enough — the specific \
proposed capability must already be covered. Note that click has NO built-in \
option grouping in help output (that is the third-party click-option-group), \
no regex/IP parameter types, no option deprecation warnings, and no command \
aliases.
- It is really a bug fix, or needs network/credentials.

When the proposed capability is a genuinely new public API or new observable \
behaviour not covered by an existing one you can name, KEEP it.

Ideas:
{compact}

Return a JSON object mapping every idea id to either the string "KEEP" or a \
short drop reason starting with "DROP:" (including the exact existing API for \
exists-upstream drops). When unsure whether it exists upstream, DROP it."""
    schema = {
        "type": "OBJECT",
        "properties": {i["id"]: {"type": "STRING"} for i in ideas},
        "required": [i["id"] for i in ideas],
    }
    return complete_json(prompt, schema)


def select_diverse(
    ideas: list[dict[str, Any]], count: int | None = None
) -> list[dict[str, Any]]:
    """Greedy pick of `count` ideas, preferring uncovered categories."""
    n = count or config.TASK_COUNT
    remaining = sorted(
        ideas, key=lambda i: (i.get("difficulty") != "medium", i["id"])
    )
    picked: list[dict[str, Any]] = []
    covered: set[str] = set()
    # Pass 1: one per uncovered category.
    for idea in remaining:
        if len(picked) >= n:
            break
        if idea["category"] not in covered:
            picked.append(idea)
            covered.add(idea["category"])
    # Pass 2: fill up to n with leftovers.
    for idea in remaining:
        if len(picked) >= n:
            break
        if idea not in picked:
            picked.append(idea)
    return picked


def filter_and_select(
    ideas: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Full pipeline. Returns (selected, all-with-decisions)."""
    kept, dropped = rule_based_filter(ideas)
    kept, dropped_kw = keyword_upstream_check(kept)
    dropped += dropped_kw

    verdicts = llm_judge(kept)
    survivors: list[dict[str, Any]] = []
    for idea in kept:
        verdict = verdicts.get(idea["id"], "DROP: no verdict")
        if verdict.strip().upper() == "KEEP":
            idea["_judge"] = "KEEP"
            survivors.append(idea)
        else:
            idea["_drop_reason"] = verdict
            dropped.append(idea)

    selected = select_diverse(survivors)
    selected_ids = {i["id"] for i in selected}
    for idea in survivors:
        if idea["id"] not in selected_ids:
            idea["_drop_reason"] = "not among the 5 most diverse"
            dropped.append(idea)
    for idea in selected:
        idea["_select_reason"] = (
            f"selected for category '{idea['category']}' diversity"
        )
    return selected, dropped
