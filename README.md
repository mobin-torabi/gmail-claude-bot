# Gmail Auto-Reply Bot (Claude Code)

Polls your Gmail inbox via the **Gmail API (OAuth)** and automatically replies to
new emails using **Claude Code** (`claude -p`).

## How it works
1. `main.py` polls Gmail every `POLL_INTERVAL_SECONDS` (default 30s).
2. New inbox messages are detected via the Gmail **history API** (no re-processing).
3. Each non-automated email is sent to Claude Code, which drafts a reply.
4. The reply is sent **in the same thread** and the original is marked read.

Self-sent mail and `no-reply`/automated senders are skipped automatically.

## Files
| File | Purpose |
|------|---------|
| `main.py` | The listener loop |
| `gmail_client.py` | Gmail API: auth, read, send |
| `claude_reply.py` | Calls Claude Code to draft replies |
| `config.py` | Settings (reads `.env`) |
| `authorize.py` | One-time OAuth consent → `token.json` |
| `test_pipeline.py` | Smoke test (reads latest email, drafts a reply, sends nothing) |
| `run_listener.bat` | Double-click to start the listener |
| `credentials.json` | Your Google OAuth client secret |
| `token.json` | Cached user token (created after consent) |
| `last_history.txt` | Last processed Gmail historyId |

## Running
- **Start:** double-click `run_listener.bat` (or `py main.py`). Close the window to stop.
- **Re-authorize** (e.g. token revoked/expired): delete `token.json`, run `py authorize.py`.

## Settings (`.env`)
```
YOUR_EMAIL=mobintorabi592@gmail.com
POLL_INTERVAL_SECONDS=30
SEND_REPLIES=1     # 1 = actually send; 0 = dry-run (log only)
```

## Notes / caveats
- The OAuth app is in **Testing** mode, so the refresh token can expire after ~7
  days of the app being unverified. If replies stop, delete `token.json` and
  re-run `py authorize.py`. (Publishing the app removes this limit.)
- Replies are signed **"AI Assistant"** — edit the prompt in `claude_reply.py` to change tone/signature.
- **Secrets:** `credentials.json`, `token.json`, and `.env` contain credentials —
  do not share or commit them.
