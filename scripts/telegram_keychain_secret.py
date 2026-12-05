#!/usr/bin/env python3
"""macOS Keychain bridge for the profile's ``secrets.command`` source.

The operator creates service ``hermes-telegram-default``, account ``default``.
The helper writes only to the captured secret-source pipe, never to logs.
"""
from __future__ import annotations

import re
import subprocess
import sys

_TOKEN = re.compile(r"[0-9]{6,}:[A-Za-z0-9_-]{30,}\Z")
_ITEM_NAME = re.compile(r"[A-Za-z0-9._-]+\Z")


def keychain_env_line(
    security: str = "/usr/bin/security", *, service: str = "hermes-telegram-default", account: str = "default",
) -> str:
    """Return a single dotenv line or nothing; never surface Keychain diagnostics."""
    if not (_ITEM_NAME.fullmatch(service) and _ITEM_NAME.fullmatch(account)):
        return ""
    try:
        result = subprocess.run(
            [security, "find-generic-password", "-a", account, "-s", service, "-w"],
            capture_output=True, text=True, timeout=2, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    token = result.stdout.strip()
    return f"TELEGRAM_BOT_TOKEN={token}\n" if result.returncode == 0 and _TOKEN.fullmatch(token) else ""


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.stdout.write(keychain_env_line())
    elif len(sys.argv) == 3:
        sys.stdout.write(keychain_env_line(service=sys.argv[1], account=sys.argv[2]))
