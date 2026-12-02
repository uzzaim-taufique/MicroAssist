"""Error messages shown to the user (SCRUM-8)."""

import importlib
import json
import re

# google-genai 2.x sends requests with the "httpx" library and 3.x with "httpx2".
# Both have the same exception classes, so we catch whichever ones exist.
_HTTP_LIBS = []
for _name in ("httpx", "httpx2"):
    try:
        _HTTP_LIBS.append(importlib.import_module(_name))
    except ImportError:
        pass

# Google AI did not answer in time.
TIMEOUT_EXCEPTIONS = tuple(lib.TimeoutException for lib in _HTTP_LIBS)
# No internet / could not reach Google AI (TimeoutException is a subclass,
# so always check TIMEOUT_EXCEPTIONS first).
CONNECTION_EXCEPTIONS = tuple(lib.TransportError for lib in _HTTP_LIBS) + (OSError,)

EMPTY_INPUT = "Please enter your project requirements."
MISSING_API_KEY = ("API key not found. Add GEMINI_API_KEY to your .env file "
                   "and try again.")
CONNECTION_FAILED = ("Could not connect to Google AI. Check your internet "
                     "connection and try again.")
TIMED_OUT = "Google AI took too long to respond. Please try again in a moment."
SERVICE_ERROR = ("Google AI returned an error. Check that your API key is "
                 "correct, or try again later.")
EMPTY_RESPONSE = ("No recommendation was received. Please try again or "
                  "describe your project in more detail.")
BUSY = ("Google AI is busy right now (too many requests). Please wait a "
        "minute and try again.")
RATE_LIMIT = ("Too many requests to Google AI in the last minute. Please wait "
              "about a minute and try again.")
DAILY_LIMIT = ("The free daily limit for Google AI has been reached for every "
               "model MicroAssist can use. It resets at 1 PM Pakistan time "
               "(midnight US Pacific).")
MODEL_UNAVAILABLE = ("The Google AI model is not available for this API key. "
                     "Set MICROASSIST_MODEL in .env to another model "
                     "(run: py check_models.py).")

# Kinds of Google AI errors (SCRUM-39). The gateway uses them to decide
# whether to wait, switch model or stop.
KIND_BUSY = "busy"            # 500/502/503/504: overloaded, try again
KIND_RATE_LIMIT = "minute"    # 429 per-minute quota: wait, then try again
KIND_DAILY_LIMIT = "daily"    # 429 per-day quota: switch to another model
KIND_UNAVAILABLE = "missing"  # 404: model not available, switch model
KIND_OTHER = "other"          # wrong key, bad request: stop


def classify_api_error(exc):
    """Return one of the KIND_* values for an error returned by Google AI."""
    code = getattr(exc, "code", None)
    if code in (500, 502, 503, 504):
        return KIND_BUSY
    if code == 404:
        return KIND_UNAVAILABLE
    if code == 429:
        details = json.dumps(getattr(exc, "details", None) or {})
        return KIND_DAILY_LIMIT if "PerDay" in details else KIND_RATE_LIMIT
    return KIND_OTHER


def retry_delay_seconds(exc, default=None):
    """The wait Google asks for in a 429 error ("retryDelay": "37s"), or default."""
    details = json.dumps(getattr(exc, "details", None) or {})
    match = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', details)
    return float(match.group(1)) if match else default


def api_error_message(exc):
    """Choose the right friendly message for an error returned by Google AI."""
    return {
        KIND_BUSY: BUSY,
        KIND_RATE_LIMIT: RATE_LIMIT,
        KIND_DAILY_LIMIT: DAILY_LIMIT,
        KIND_UNAVAILABLE: MODEL_UNAVAILABLE,
    }.get(classify_api_error(exc), SERVICE_ERROR)


class MicroAssistError(Exception):
    """An error with a friendly message that is safe to show to the user."""