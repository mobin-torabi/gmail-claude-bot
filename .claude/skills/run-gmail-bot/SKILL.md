---
name: run-gmail-bot
description: Start, stop, re-authorize, or troubleshoot the Gmail auto-reply bot (polls Gmail and replies with Claude). Use when the user wants to run the gmail bot, start/stop the listener, fix its auth, or test it.
---

# Run the Gmail auto-reply bot

Polls Gmail via the Gmail API and auto-replies to new inbox messages using
Claude Code, logging to Google Sheets. Lives in this `gmail-claude-bot` project
(the folder with `main.py`). Run commands from there.

## First-time setup
1. Add your Google OAuth client as `credentials.json` (Desktop app, Gmail API +
   Sheets API enabled).
2. Copy `.env.example` to `.env` and set your values (see Settings).
3. Authorize once: `py authorize.py` (opens a browser; creates `token.json`).

## Run
- **Start the listener:** double-click `run_listener.bat`, or `py main.py`.
  Close the window to stop.
- **Smoke test (sends nothing):** `py test_pipeline.py` — reads the latest email
  and drafts a reply without sending.

## Settings (`.env`)
- `YOUR_EMAIL` — the Gmail address to operate as.
- `POLL_INTERVAL_SECONDS` — how often to poll (default 30).
- `SEND_REPLIES` — `1` to actually send, `0` for dry-run (log only).

## Troubleshooting
- **Replies stopped / auth error:** the OAuth app may be in "Testing" mode where
  the token expires (~7 days). Delete `token.json` and run `py authorize.py` again.
  Publishing the consent screen removes this limit.
- **Reply tone/signature:** edit the prompt in `claude_reply.py`.
- **Don't want to send yet:** set `SEND_REPLIES=0` to dry-run.

## Files
`main.py` (loop) · `gmail_client.py` (Gmail API) · `claude_reply.py` (drafts via
Claude) · `config.py` (reads `.env`) · `authorize.py` (one-time OAuth) ·
`test_pipeline.py` (smoke test).

## Secrets (never commit)
`credentials.json`, `token.json`, `.env`, `sheet_id.txt` — all git-ignored.
