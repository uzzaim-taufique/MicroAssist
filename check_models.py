"""Check which Gemini models work right now (SCRUM-39). Run:  py check_models.py

Run it before testing or the demo. It sends one tiny request to each model
MicroAssist can use and shows which ones answer, so you know which model to
put in .env. Each model is tried once (no retries), so it takes a few seconds.
"""

import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

import errors
from microassist import gateway
from microassist import recommender, router

STATUS = {
    errors.KIND_BUSY: "busy (overloaded, try again soon)",
    errors.KIND_RATE_LIMIT: "per-minute limit (wait a minute)",
    errors.KIND_DAILY_LIMIT: "daily limit used up (resets 1 PM PKT)",
    errors.KIND_UNAVAILABLE: "not available for this key",
    errors.KIND_OTHER: "error",
}


def models_used():
    """Every model the app may use: main model, router model and backups (no repeats)."""
    main = os.getenv("MICROASSIST_MODEL", recommender.DEFAULT_MODEL)
    lite = os.getenv("MICROASSIST_ROUTER_MODEL", router.DEFAULT_MODEL)
    names = [main, lite] + gateway.fallback_models()
    return list(dict.fromkeys(names))


def check_model(client, model):
    """Return (ok, status text, seconds) for one model."""
    start = time.time()
    try:
        client.models.generate_content(
            model=model, contents="Reply with the word OK.",
            config=types.GenerateContentConfig(http_options=types.HttpOptions(timeout=20000)))
        return True, "OK", time.time() - start
    except genai_errors.APIError as exc:
        return False, f"{exc.code} {STATUS[errors.classify_api_error(exc)]}", time.time() - start
    except Exception as exc:  # timeout or no internet
        return False, type(exc).__name__, time.time() - start


def main():
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print(errors.MISSING_API_KEY)
        return
    client = genai.Client(api_key=api_key)
    print("MicroAssist model check\n")
    working = []
    for model in models_used():
        ok, status, seconds = check_model(client, model)
        print(f"  {'OK ' if ok else 'X  '} {model:<28} {status} ({seconds:.1f} s)")
        if ok:
            working.append(model)
    print()
    if working:
        full = [m for m in working if "lite" not in m]  # lite models are weaker at using tools
        best = full[0] if full else working[0]
        print(f"Ready: {len(working)} model(s) working. Best choice for MICROASSIST_MODEL: {best}")
    else:
        print("No model is working right now. Try again in a few minutes.")


if __name__ == "__main__":
    main()
