"""Answer cache (SCRUM-39): a repeated question is answered without Google AI.

Answers are saved in cache/answers.json for 24 hours. The same question
(ignoring capital letters and extra spaces) then gets the saved answer at
once, which saves the free daily quota during testing and the demo.
Set MICROASSIST_CACHE=off in .env to turn it off.
"""

import hashlib
import json
import os
import time
from pathlib import Path

CACHE_PATH = Path(__file__).resolve().parent.parent / "cache" / "answers.json"
MAX_AGE_SECONDS = 24 * 60 * 60


def enabled():
    return os.getenv("MICROASSIST_CACHE", "on").strip().lower() not in ("off", "0", "false", "no")


def _key(text):
    normal = " ".join(text.lower().split())
    return hashlib.sha256(normal.encode("utf-8")).hexdigest()


def _load():
    try:
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def get(text, now=None):
    """Return the saved answer data for this question, or None."""
    if not enabled():
        return None
    item = _load().get(_key(text))
    now = time.time() if now is None else now
    if item and now - item["saved_at"] < MAX_AGE_SECONDS:
        return item["data"]
    return None


def put(text, data, now=None):
    """Save the answer data for this question (errors while saving are ignored)."""
    if not enabled():
        return
    items = _load()
    items[_key(text)] = {"saved_at": time.time() if now is None else now, "data": data}
    try:
        CACHE_PATH.parent.mkdir(exist_ok=True)
        CACHE_PATH.write_text(json.dumps(items, indent=1), encoding="utf-8")
    except OSError:
        pass  # the cache must never stop the app from answering