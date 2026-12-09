"""
check_model.py — Minimal one-call smoke test for the configured Groq model.

Reads GROQ_API_KEY and GROQ_MODEL from .env.
Makes ONE call with max_tokens=50.
Tries JSON mode first; falls back to plain mode if rejected.
Prints PASS or FAIL + error type/message (never the API key).
"""

import os
import json
import re
import sys

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL")

# --- Validate env vars ---
if not GROQ_API_KEY:
    print("FAIL - Missing GROQ_API_KEY in .env")
    sys.exit(1)
if not GROQ_MODEL:
    print("FAIL - Missing GROQ_MODEL in .env")
    sys.exit(1)

print(f"Testing model: {GROQ_MODEL}")

PROMPT = 'Return JSON {"ok": true}'


def _safe_error(err_str: str) -> str:
    """Mask API key if it accidentally appears in an error message."""
    return err_str.replace(GROQ_API_KEY, "***") if GROQ_API_KEY in err_str else err_str


def _extract_json(content: str) -> dict:
    """Strip fences and extract JSON object from content."""
    text = content.strip()
    for fence in ("```json", "```"):
        if text.startswith(fence):
            text = text[len(fence):]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()

    # Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fallback: first { ... last }
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return json.loads(text[start:end + 1])

    raise ValueError(f"No JSON object found in response: {content}")


# ------------------------------------------------------------------
# Attempt 1: WITH response_format (JSON mode)
# ------------------------------------------------------------------
print("Attempt 1: JSON mode (response_format={'type': 'json_object'}) ...")
try:
    llm_json = ChatGroq(
        model=GROQ_MODEL,
        temperature=0.1,
        max_tokens=50,
        model_kwargs={"response_format": {"type": "json_object"}},
        groq_api_key=GROQ_API_KEY,
    )
    response = llm_json.invoke([HumanMessage(content=PROMPT)])
    result = _extract_json(response.content)
    print(f"PASS — JSON mode works. Parsed response: {result}")
    sys.exit(0)

except Exception as e:
    err_safe = _safe_error(str(e))
    print(f"  JSON mode failed: {type(e).__name__}: {err_safe}")
    # Only try fallback if the error looks like a mode-rejection, not auth/network
    json_mode_errors = ("response_format", "json_object", "unsupported", "400")
    if not any(kw in err_safe.lower() for kw in json_mode_errors):
        print(f"FAIL — Not a JSON-mode rejection; stopping. {type(e).__name__}: {err_safe}")
        sys.exit(1)

# ------------------------------------------------------------------
# Attempt 2: WITHOUT response_format (plain mode + regex extraction)
# ------------------------------------------------------------------
print("Attempt 2: Plain mode (no response_format) with regex JSON extraction ...")
try:
    llm_plain = ChatGroq(
        model=GROQ_MODEL,
        temperature=0.1,
        max_tokens=50,
        groq_api_key=GROQ_API_KEY,
    )
    response2 = llm_plain.invoke([HumanMessage(content=PROMPT)])
    result2 = _extract_json(response2.content)
    print(f"PASS — Plain mode works. Parsed response: {result2}")
    print(
        "NOTE: graph.py will automatically fall back to plain mode for this model "
        "when it detects a JSON-mode rejection."
    )
    sys.exit(0)

except Exception as e2:
    err_safe2 = _safe_error(str(e2))
    print(f"FAIL — {type(e2).__name__}: {err_safe2}")
    sys.exit(1)
