"""Propose feature ideas for pallets/click with the LLM."""

from __future__ import annotations

import ast
import json
from typing import Any

from . import config
from .llm import complete_json

CATEGORIES = [
    "parameter types/validation",
    "option/argument handling",
    "help-text formatting",
    "shell completion",
    "command groups/chaining",
    "context/config handling",
    "prompts/terminal UI helpers",
    "error/exit-code behaviour",
]

_IDEA_SCHEMA: dict[str, Any] = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "id": {"type": "STRING"},
            "title": {"type": "STRING"},
            "summary": {"type": "STRING"},
            "affected_files": {"type": "ARRAY", "items": {"type": "STRING"}},
            "public_api_change": {"type": "STRING"},
            "behaviours_to_test": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
                "minItems": 3,
            },
            "difficulty": {"type": "STRING", "enum": ["easy", "medium", "hard"]},
            "category": {"type": "STRING", "enum": CATEGORIES},
            "estimated_changed_lines": {"type": "INTEGER"},
        },
        "required": [
            "id",
            "title",
            "summary",
            "affected_files",
            "public_api_change",
            "behaviours_to_test",
            "difficulty",
            "category",
            "estimated_changed_lines",
        ],
    },
}


def build_repo_map() -> str:
    """Module list + public API names + first docstring lines from src/click."""
    src = config.CLICK_REPO / "src" / "click"
    lines: list[str] = []
    for path in sorted(src.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        public: list[str] = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not (
                node.name.startswith("_")
            ):
                doc = ast.get_docstring(node) or ""
                first = doc.splitlines()[0] if doc else ""
                kind = "class" if isinstance(node, ast.ClassDef) else "def"
                entry = f"{kind} {node.name}"
                if first:
                    entry += f" — {first[:80]}"
                public.append(entry)
        lines.append(f"## {path.name}\n" + "\n".join(public[:40]))
    return "\n\n".join(lines)


def _prompt(repo_map: str, count: int) -> str:
    cats = "\n".join(f"- {c}" for c in CATEGORIES)
    return f"""You are designing feature-development tasks for the pallets/click \
repository (version {config.BASE_TAG}). Each task will be given to an AI that \
must implement the feature from a written instruction only.

Here is a map of the click source code:

{repo_map}

Propose {count} NEW feature ideas. Rules:
- Features or behaviour changes only. NO bug fixes.
- The feature must NOT already exist in click {config.BASE_TAG} or upstream main.
- Small enough to implement in roughly 20-150 changed lines, big enough to not \
be a one-line change.
- No network access, no credentials, no external services.
- Deterministic: testable with plain pytest, no time/random dependence.
- Spread ideas across these categories (aim for variety):
{cats}

For each idea give: id (kebab-case), title, summary (2-3 sentences), \
affected_files (paths under src/click/), public_api_change (exact new \
function/parameter/flag names and signatures), behaviours_to_test (at least 3 \
concrete observable behaviours), difficulty, category (exactly one from the \
list above), estimated_changed_lines (integer).

Return ONLY the JSON array."""


def ideate(count: int | None = None) -> list[dict[str, Any]]:
    """Ask the LLM for at least `count` ideas; returns the raw idea list."""
    n = count or config.IDEATION_COUNT
    ideas = complete_json(_prompt(build_repo_map(), n), _IDEA_SCHEMA)
    if not isinstance(ideas, list):
        raise ValueError("LLM did not return a JSON array of ideas")
    return ideas


def save_ideas(ideas: list[dict[str, Any]], filename: str) -> None:
    """Write ideas to evidence/<filename> in a stable order."""
    path = config.EVIDENCE_DIR / filename
    path.write_text(
        json.dumps(ideas, indent=2, sort_keys=True), encoding="utf-8"
    )
