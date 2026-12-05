---
title: ACP results on Telegram (private Mac setup)
---

# ACP results on Telegram (private Mac setup)

This optional setup combines a **two-way Telegram bot** with **outbound-only
completion notices** from VS Code ACP sessions. They are separate conversations:
turning on Telegram does not mirror an editor transcript. The reusable scripts
are in the Hermes checkout; account settings and destination IDs belong in the
active profile's `config.yaml`. The example below uses the default profile.
If your shell says `hermes: command not found` in a Git checkout, use
`./.hermes/bin/hermes` from the checkout root instead. Check `hermes config path`
(or the wrapper's `config path`) before writing: it should point to your active
profile, not the project. A destination shown in `config.yaml` need not appear
in `hermes send --list telegram` until the channel directory discovers it.

**Security boundary:** a Telegram sender authorized to chat with Hermes can reach
its agent tools. Never use `*` or a group-wide chat allowlist for a personal bot.
Do not install the Telegram QR/dashboard or `hermes gateway setup` shortcut when
you want Keychain storage: those flows write `TELEGRAM_BOT_TOKEN` to `.env`.

## 1. Operator prepares the bot and Keychain

Create the bot with BotFather, start its private chat, and record your numeric
Telegram user ID. On macOS, add the bot token as a **generic password** with
account `default` and service `hermes-telegram-default` in your login Keychain.
For example, **the operator** can run this command and type the token at its
interactive prompt (never append it as an argument):

```sh
security add-generic-password -U -a default -s hermes-telegram-default -w
```

No token should be pasted into chat, committed, echoed in a shell, or written
to the profile's `.env`. `scripts/telegram_keychain_secret.py` uses
`security find-generic-password` internally when Hermes starts. It checks the
token's shape, emits only `TELEGRAM_BOT_TOKEN=...` to Hermes' captured secret
pipe, discards diagnostics, and fails quietly if the Keychain is locked or
requests interactive authorization. If the item you already created uses
different service/account labels, pass those two **non-secret** labels after
the helper path in `secrets.command.command`; only letters, digits, `.`, `_`
and `-` are supported. Never pass the token there. The secret source runs the
helper with a three-second deadline. Do not print its output while diagnosing
it. The command source does not override an existing token from the shell or
`.env` by default; privately check for an old `TELEGRAM_BOT_TOKEN` without
printing its value. Do not enable `override_existing` as a shortcut.

## 2. Set the private destination and access policy first

From the Hermes installation, replace `<YOUR_NUMERIC_ID>` **locally**, not in a
project repository. `hermes config set` writes to the active profile's
`config.yaml`; it does not store the token.

```sh
hermes config set platforms.telegram.extra.allow_from '["<YOUR_NUMERIC_ID>"]'
hermes config set platforms.telegram.home_channel '{"platform":"telegram","chat_id":"<YOUR_NUMERIC_ID>","name":"Private DM"}'
hermes config set gateway.allow_all_users false
```

Do not set `group_allowed_chats`, `group_allow_from`, or an allow-all flag.
Check existing environment or managed configuration for overrides before
starting: `TELEGRAM_ALLOW_ALL_USERS`, `GATEWAY_ALLOW_ALL_USERS`, and
`TELEGRAM_ALLOWED_USERS` can affect authorization. An external secret source's
allowlist value can take precedence over YAML. The bot should have no other
profile using the same token.

Only **after** the allowlist is verified, configure the helper and enable the
Telegram adapter:

```sh
hermes config set secrets.command.command '/ABSOLUTE/PATH/TO/hermes-agent/scripts/telegram_keychain_secret.py'
hermes config set secrets.command.enabled true
hermes config set platforms.telegram.enabled true
```

Inspect `hermes config get platforms.telegram.extra.allow_from` and
`hermes config get platforms.telegram.enabled`; do **not** run `hermes config
get TELEGRAM_BOT_TOKEN` or a command that prints the helper output. Restart
the manually launched gateway in the same profile to hydrate the secret and
connect the Telegram adapter; do not install a service as part of this setup.
Restart the VS Code ACP session after enabling the hook if it was already open.
Verify a DM only from your own user ID. An authorized bot chat has agent/tool
access, but it does not continue the VS Code ACP session automatically.

## 3. Add ACP completion notices

The optional shell hook below receives the entire `post_llm_call` payload
**locally**, but the script sends only a short marked summary or a fixed
completion notice. It ignores non-ACP events. Add one entry to the global
profile, substituting the absolute Hermes checkout path and the absolute
path to its installed CLI wrapper. The wrapper argument is needed when VS Code
does not put `hermes` on `PATH`:

```sh
hermes config set hooks.post_llm_call '[{"command":"/ABSOLUTE/PATH/TO/hermes-agent/scripts/acp_telegram_notice.py /ABSOLUTE/PATH/TO/hermes-agent/.hermes/bin/hermes","timeout":20}]'
```

Shell hooks require consent per exact `(event, command)` pair. Review the script,
then approve that **one** hook using the foreground CLI consent prompt or the
documented manual allowlist format. Do not use global `hooks_auto_accept` merely
to approve this hook. Check `hermes hooks list` for consent before testing.

For a useful phone summary, make the final ACP reply include exactly one short,
non-sensitive section:

```text
<!-- telegram-summary -->
Corregí el problema de inicio; las pruebas relevantes pasaron.
<!-- /telegram-summary -->
```

The script removes the marker and sends at most 320 characters. It refuses a
summary with obvious paths, addresses, home-device terms, URLs or anything the
shared egress secret redactor changes. An unmarked or rejected summary yields
only “Tarea terminada; revisa el resultado en VS Code.” This deliberate
fail-closed policy avoids automatically forwarding raw final answers, which
could contain private data. A global instruction in the profile's `SOUL.md`
could request the marker on each ACP final response, but it would also affect
other surfaces and new sessions; review that tradeoff before adding it. The
marker is a content-selection mechanism, **not** a guarantee that arbitrary
personal details are safe to publish. Keep sensitive tasks unmarked.

Use a non-sensitive test message with `hermes send --to telegram` on stdin,
confirm it on the phone, then send `/status` and one harmless conversational
prompt from the *authorized* Telegram account. `/status` reporting
`Agent Running: No` means that session is idle, not that the gateway is down.
Check `hermes hooks list` shows the exact `post_llm_call` command as allowed
and `hermes hooks doctor` passes; finish a real task in a new VS Code ACP turn
with the marked summary and confirm one suitable notification. These are
separate checks: a successful one-off send does not prove incoming chat or the
ACP hook works. The hook covers normally completed turns, not guaranteed
failure/cancellation notices. Delivery
can fail if the Mac sleeps, the Keychain is locked, or the network is
unavailable. `hermes send` does not need a running gateway, but Telegram
**conversations** do. With a manually started gateway, start it again after a
Mac reboot; no permanent service is installed.
