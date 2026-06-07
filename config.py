import os
from dotenv import load_dotenv

load_dotenv()

# Your Gmail address (used to skip self-sent mail and as the "me" identity).
YOUR_EMAIL = os.getenv("YOUR_EMAIL", "").lower()

# How often to poll for new mail.
POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "30"))

# OAuth: the client secrets you downloaded from Google Cloud.
CREDENTIALS_FILE = os.getenv("CREDENTIALS_FILE", "credentials.json")
# Where the minted user token (access + refresh) is cached after first consent.
TOKEN_FILE = os.getenv("TOKEN_FILE", "token.json")

# Tracks the last Gmail historyId we processed, so we only handle new mail.
LAST_HISTORY_FILE = os.getenv("LAST_HISTORY_FILE", "last_history.txt")

# gmail.modify covers read + mark-as-read + send; spreadsheets lets us log to Sheets.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/spreadsheets",
]

# Google Sheets logging.
SHEET_ID_FILE = os.getenv("SHEET_ID_FILE", "sheet_id.txt")
SHEET_TITLE = os.getenv("SHEET_TITLE", "Gmail Auto-Reply Log")
SHEET_TAB = os.getenv("SHEET_TAB", "Emails")

# Only auto-reply when the bot has been explicitly opted in. Set to "1" to allow
# replying to every new inbox message; otherwise it runs in dry-run (logs only).
SEND_REPLIES = os.getenv("SEND_REPLIES", "0") == "1"
