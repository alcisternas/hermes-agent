#!/usr/bin/env python3
"""Optional profile-global post_llm_call hook: a small ACP completion notice.

The full hook payload stays on this Mac. Only a deliberately marked, short and
screened excerpt may leave for the profile's Telegram home channel; otherwise
send a fixed completion notice. Configure as an approved shell hook, not as a
project-local script. No credentials or destination identifiers live here.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

_SUMMARY = re.compile(r"<!-- telegram-summary -->(.*?)<!-- /telegram-summary -->", re.IGNORECASE | re.DOTALL)
_PRIVATE = re.compile(
    r"(?:https?://|\b(?:home assistant|sensor\.|switch\.|cámara|camara|casa|domicilio)\b|"
    r"(?:/Users/|/home/|~/|\\\\Users\\\\)|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"\b\+?\d[\d ()-]{8,}\d\b)", re.IGNORECASE,
)
_FALLBACK = "Tarea terminada; revisa el resultado en VS Code."


def build_notice(event: dict) -> str | None:
    """Ignore non-ACP events and never publish an unmarked final response."""
    if event.get("hook_event_name") != "post_llm_call":
        return None
    extra = event.get("extra")
    if not isinstance(extra, dict) or extra.get("platform") != "acp":
        return None
    response = extra.get("assistant_response")
    match = _SUMMARY.search(response) if isinstance(response, str) else None
    summary = " ".join(match.group(1).split()) if match else ""
    if summary and len(summary) <= 320 and not _PRIVATE.search(summary):
        # scripts/ is outside the import path when a hook runs from another workspace.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from agent.redact import redact_for_egress
        if redact_for_egress(summary, urls=True) == summary:
            return f"Hermes · VS Code\n{summary}"
    return f"Hermes · VS Code\n{_FALLBACK}"


def main(payload: str, cli: str = "hermes") -> int:
    try:
        event = json.loads(payload)
    except (TypeError, ValueError):
        return 0
    notice = build_notice(event) if isinstance(event, dict) else None
    if notice is None:
        return 0
    try:
        result = subprocess.run(
            [cli, "send", "--to", "telegram"], input=notice,
            capture_output=True, text=True, timeout=15, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        print("ACP Telegram notice: delivery unavailable", file=sys.stderr)
        return 1
    if result.returncode:
        print("ACP Telegram notice: delivery failed", file=sys.stderr)
    return 0 if result.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.stdin.read(), sys.argv[1] if len(sys.argv) == 2 else "hermes"))
