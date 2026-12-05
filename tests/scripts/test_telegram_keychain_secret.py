"""The macOS Keychain helper never prints a token on failure."""

from scripts.telegram_keychain_secret import keychain_env_line


def test_keychain_helper_emits_only_telegram_key_from_private_lookup(tmp_path):
    helper = tmp_path / "fake-security"
    helper.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "assert sys.argv[1:] == ['find-generic-password', '-a', 'default', '-s', 'hermes-telegram-default', '-w']\n"
        "print('111111:' + 'A' * 35)\n"
    )
    helper.chmod(0o700)
    assert keychain_env_line(str(helper)) == "TELEGRAM_BOT_TOKEN=111111:" + "A" * 35 + "\n"


def test_keychain_helper_suppresses_bad_output_and_errors(tmp_path):
    helper = tmp_path / "fake-security"
    helper.write_text("#!/bin/sh\nprintf 'bad\\nvalue\\n'\nprintf 'private diagnostics' >&2\nexit 1\n")
    helper.chmod(0o700)
    assert keychain_env_line(str(helper)) == ""
    helper.write_text("#!/bin/sh\nprintf '111111:valid\\nINJECTED=secret\\n'\n")
    assert keychain_env_line(str(helper)) == ""


def test_keychain_helper_can_select_an_existing_service_and_account(tmp_path):
    helper = tmp_path / "fake-security"
    helper.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "assert sys.argv[1:] == ['find-generic-password', '-a', 'my-account', '-s', 'my-bot', '-w']\n"
        "print('111111:' + 'A' * 35)\n"
    )
    helper.chmod(0o700)
    assert keychain_env_line(str(helper), service="my-bot", account="my-account").startswith("TELEGRAM_BOT_TOKEN=")
    assert keychain_env_line(str(helper), service="my-bot;echo bad") == ""
