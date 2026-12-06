"""One thin wrapper for the LLM API: JSON mode, retries, on-disk cache.

Only Gemini (REST) is implemented; the key comes from the environment
(see .env.example). Never log or write the key anywhere.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

from . import config

load_dotenv(config.ROOT / ".env")

_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent"
)
_TIMEOUT_S = 120
_MAX_ATTEMPTS = 3


class LLMError(RuntimeError):
    """Raised when the LLM call fails after all retries."""


def _api_key() -> str:
    key = os.environ.get(config.LLM_API_KEY_ENV, "").strip()
    if not key:
        raise LLMError(
            f"{config.LLM_API_KEY_ENV} is not set. Put it in .env "
            "(see .env.example)."
        )
    return key


def _cache_path(prompt: str, schema: dict[str, Any] | None) -> Path:
    digest = hashlib.sha256(
        json.dumps(
            {"m": config.LLM_MODEL, "p": prompt, "s": schema},
            sort_keys=True,
        ).encode()
    ).hexdigest()
    return config.CACHE_DIR / f"{digest}.json"


def _call_api(prompt: str, schema: dict[str, Any] | None, model: str) -> str:
    """Single Gemini generateContent call; returns the raw text part."""
    generation_config: dict[str, Any] = {
        "temperature": config.LLM_TEMPERATURE,
        "responseMimeType": "application/json",
    }
    if schema is not None:
        generation_config["responseSchema"] = schema
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }
    resp = requests.post(
        _API_URL.format(model=model),
        params={"key": _api_key()},
        json=body,
        timeout=_TIMEOUT_S,
    )
    if resp.status_code != 200:
        raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as exc:
        raise LLMError(f"unexpected response shape: {str(data)[:300]}") from exc


def complete_json(prompt: str, schema: dict[str, Any] | None = None) -> Any:
    """Return parsed JSON from the LLM. Cached; 3 attempts with backoff."""
    config.CACHE_DIR.mkdir(exist_ok=True)
    cache = _cache_path(prompt, schema)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))

    models = [config.LLM_MODEL, config.LLM_FALLBACK_MODEL]
    last_error: Exception | None = None
    for model in models:
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                text = _call_api(prompt, schema, model)
                parsed = json.loads(text)
                cache.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
                return parsed
            except (LLMError, json.JSONDecodeError, requests.RequestException) as exc:
                last_error = exc
                if attempt < _MAX_ATTEMPTS:
                    time.sleep(5 * attempt)
    raise LLMError(f"LLM failed on {models}: {last_error}")
