import datetime
import logging
import socket
import ssl
import time

from googleapiclient.discovery import build

from config import SHEET_ID_FILE, SHEET_TITLE, SHEET_TAB

logger = logging.getLogger(__name__)

# Transient connection errors worth retrying (common behind VPNs/proxies).
_TRANSIENT_ERRORS = (ssl.SSLError, socket.error, socket.timeout, ConnectionError, OSError)


def _execute(request, attempts: int = 4):
    """Execute a Google API request, retrying transient network errors with backoff."""
    for attempt in range(1, attempts + 1):
        try:
            return request.execute()
        except _TRANSIENT_ERRORS as e:
            if attempt == attempts:
                raise
            wait = 2 ** (attempt - 1)  # 1s, 2s, 4s
            logger.warning(f"Transient error ({e}); retry {attempt}/{attempts - 1} in {wait}s")
            time.sleep(wait)

# Order of columns written to the sheet.
HEADER = [
    "Logged At",
    "Email Date",
    "From",
    "Subject",
    "Body",
    "Thread ID",
    "Auto-Replied",
    "Reply Preview",
]

# Google Sheets allows up to 50000 chars/cell; keep things sane.
MAX_BODY_CHARS = 5000
MAX_REPLY_CHARS = 1000


def build_sheets_service(creds):
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def _load_sheet_id() -> str | None:
    try:
        with open(SHEET_ID_FILE, "r") as f:
            return f.read().strip() or None
    except FileNotFoundError:
        return None


def _save_sheet_id(sheet_id: str) -> None:
    with open(SHEET_ID_FILE, "w") as f:
        f.write(sheet_id)


def sheet_url(sheet_id: str) -> str:
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"


def get_or_create_spreadsheet(service) -> str:
    """Return the logging spreadsheet ID, creating it (with a header row) once."""
    sheet_id = _load_sheet_id()
    if sheet_id:
        return sheet_id

    spreadsheet = {
        "properties": {"title": SHEET_TITLE},
        "sheets": [{"properties": {"title": SHEET_TAB}}],
    }
    created = _execute(
        service.spreadsheets().create(body=spreadsheet, fields="spreadsheetId")
    )
    sheet_id = created["spreadsheetId"]
    _save_sheet_id(sheet_id)

    # Write the header row.
    _execute(
        service.spreadsheets().values().update(
            spreadsheetId=sheet_id,
            range=f"{SHEET_TAB}!A1",
            valueInputOption="RAW",
            body={"values": [HEADER]},
        )
    )

    logger.info(f"Created logging spreadsheet: {sheet_url(sheet_id)}")
    return sheet_id


def append_email_row(service, sheet_id: str, msg: dict, replied: bool, reply_text: str) -> None:
    """Append one received email as a row in the spreadsheet."""
    row = [
        datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        msg.get("date", ""),
        msg.get("sender", ""),
        msg.get("subject", ""),
        (msg.get("body", "") or "")[:MAX_BODY_CHARS],
        msg.get("thread_id", ""),
        "Yes" if replied else "No",
        (reply_text or "")[:MAX_REPLY_CHARS],
    ]
    _execute(
        service.spreadsheets().values().append(
            spreadsheetId=sheet_id,
            range=f"{SHEET_TAB}!A:H",
            valueInputOption="RAW",
            insertDataOption="INSERT_ROWS",
            body={"values": [row]},
        )
    )
