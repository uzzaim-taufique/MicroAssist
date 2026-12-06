"""AI gateway: every request to Google AI goes through generate() (SCRUM-39).

The free Gemini tier is often busy or limited. Instead of failing at once,
the gateway handles each kind of problem in its own way:

  busy (500/502/503/504)  -> wait 2 s, then 5 s, and try again; then switch model
  per-minute limit (429)  -> wait as long as Google asks (max 60 s) and try again
  daily limit (429)       -> switch straight to the next model (own daily quota)
  model unavailable (404) -> switch straight to the next model
  anything else           -> stop at once (for example a wrong API key)

The model list is the chosen model followed by the backup models in
MICROASSIST_FALLBACK_MODELS (.env), so all agents share the same logic.
"""

import os
import time

from google.genai import errors as genai_errors

import errors

BUSY_WAITS = (2, 5)          # seconds to wait before the 2nd and 3rd try when busy
MAX_RATE_LIMIT_WAIT = 60     # never wait longer than this for a per-minute limit
DEFAULT_FALLBACK_MODELS = "gemini-3.8-flash,gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash"


def fallback_models():
    """Backup models from .env (comma-separated), or the defaults."""
    text = os.getenv("MICROASSIST_FALLBACK_MODELS", DEFAULT_FALLBACK_MODELS)
    return [name.strip() for name in text.split(",") if name.strip()]


def models_to_try(model):
    """The chosen model first, then each backup model once."""
    return [model] + [m for m in fallback_models() if m != model]


def generate(client, *, model, contents, config, sleep=None, notify=None):
    """Call client.models.generate_content with retries and model switching."""
    sleep = sleep or time.sleep
    notify = notify or print
    models = models_to_try(model)
    last_error = None
    for number, current in enumerate(models):
        if number > 0:
            notify(f"[MicroAssist] Switching to backup model {current}...")
        retries = 0
        while True:
            try:
                return client.models.generate_content(model=current, contents=contents, config=config)
            except genai_errors.APIError as exc:
                last_error = exc
                kind = errors.classify_api_error(exc)
                if kind == errors.KIND_OTHER:
                    raise  # wrong key or bad request: retrying will not help
                if kind in (errors.KIND_DAILY_LIMIT, errors.KIND_UNAVAILABLE):
                    break  # this model cannot answer today: try the next one
                if retries >= len(BUSY_WAITS):
                    break  # still busy after all retries: try the next model
                if kind == errors.KIND_RATE_LIMIT:
                    wait = min(errors.retry_delay_seconds(exc, default=20), MAX_RATE_LIMIT_WAIT)
                    notify(f"[MicroAssist] Too many requests this minute, waiting {wait:.0f} seconds...")
                else:
                    wait = BUSY_WAITS[retries]
                    notify(f"[MicroAssist] Google AI is busy, trying again in {wait} seconds...")
                sleep(wait)
                retries += 1
    raise last_error