"""ACP completion notices send only an explicitly selected, safe summary."""

import json

import pytest

from scripts.acp_telegram_notice import build_notice, main


def _event(platform="acp", response=""):
    return {"hook_event_name": "post_llm_call", "extra": {
        "platform": platform, "assistant_response": response,
        "conversation_history": [{"role": "user", "content": "private context"}],
    }}


def test_acp_notice_uses_only_explicit_short_summary():
    event = _event(response=(
        "Full private tool output.\n"
        "<!-- telegram-summary -->\n"
        "Corregí el error de inicio y verifiqué las pruebas.\n"
        "<!-- /telegram-summary -->\n"
    ))
    assert build_notice(event) == "Hermes · VS Code\nCorregí el error de inicio y verifiqué las pruebas."
    assert build_notice(_event(platform="telegram", response=event["extra"]["assistant_response"])) is None


def test_acp_notice_omits_sensitive_summary():
    event = _event(response=(
        "<!-- telegram-summary -->\n"
        "Token 111111:ABCDEFGHIJKLMNOPQRSTUVWXYZ111111 /Users/person/private Home Assistant sensor.casa\n"
        "<!-- /telegram-summary -->"
    ))
    assert build_notice(event) == "Hermes · VS Code\nTarea terminada; revisa el resultado en VS Code."


@pytest.mark.parametrize("summary", [
    "Mira https://example.org/resultados",
    "Llama al +56912345678",
    "Consulta usuario@example.org",
    "Cambios en /Users/someone/Proyectos/privado",
    "Ver sensor.entrada en Home Assistant",
    "Un resumen que excede el límite " * 20,
])
def test_acp_notice_rejects_private_or_oversized_excerpts(summary):
    event = _event(response=f"<!-- telegram-summary -->{summary}<!-- /telegram-summary -->")
    assert build_notice(event) == "Hermes · VS Code\nTarea terminada; revisa el resultado en VS Code."


def test_acp_notice_without_marker_does_not_forward_final_answer():
    assert build_notice(_event(response="Details from a private workspace")) == (
        "Hermes · VS Code\nTarea terminada; revisa el resultado en VS Code."
    )
    assert build_notice({"hook_event_name": "on_session_end", "extra": {"platform": "acp"}}) is None


def test_acp_notice_delivers_via_hermes_stdin(monkeypatch, tmp_path):
    import os
    import subprocess

    out = tmp_path / "delivered.txt"
    shim = tmp_path / "hermes"
    shim.write_text(
        "#!/usr/bin/env python3\n"
        "import os, sys\n"
        "open(os.environ['NOTICE_TEST_OUT'], 'w').write(sys.stdin.read())\n"
        "assert sys.argv[1:] == ['send', '--to', 'telegram']\n"
    )
    shim.chmod(0o700)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("NOTICE_TEST_OUT", str(out))
    event = _event(response=(
        "<!-- telegram-summary -->Listo y probado.<!-- /telegram-summary -->"
    ))
    assert main(json.dumps(event)) == 0
    assert out.read_text() == "Hermes · VS Code\nListo y probado."


def test_acp_hook_from_another_project_uses_explicit_hermes_cli(tmp_path, monkeypatch):
    import os
    import subprocess
    import sys
    from pathlib import Path

    shim = tmp_path / "hermes"
    shim.write_text(
        "#!/usr/bin/env python3\n"
        "import os, sys\n"
        "open(os.environ['NOTICE_TEST_OUT'], 'w').write(sys.stdin.read())\n"
    )
    shim.chmod(0o700)
    out = tmp_path / "received.txt"
    # The editor need not have `hermes` on PATH.
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.setenv("NOTICE_TEST_OUT", str(out))
    script = Path(__file__).resolve().parents[2] / "scripts" / "acp_telegram_notice.py"
    result = subprocess.run(
        [sys.executable, str(script), str(shim)], cwd=tmp_path, text=True,
        input=json.dumps(_event(response="<!-- telegram-summary -->Hecho.<!-- /telegram-summary -->")),
        capture_output=True, timeout=30, check=False,
    )
    assert result.returncode == 0
    assert out.read_text() == "Hermes · VS Code\nHecho."
