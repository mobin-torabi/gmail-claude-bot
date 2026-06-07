import logging
import sys
import time

# Windows consoles default to cp1252; force UTF-8 so non-ASCII mail can't crash us.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from gmail_client import (
    get_credentials,
    build_gmail_service,
    get_new_messages,
    send_reply,
    mark_as_read,
    is_own_email,
    should_skip_sender,
)
from sheets_client import (
    build_sheets_service,
    get_or_create_spreadsheet,
    append_email_row,
    sheet_url,
)
from claude_reply import generate_reply
from config import POLL_INTERVAL_SECONDS, SEND_REPLIES

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def process_emails(gmail, sheets, sheet_id) -> None:
    messages = get_new_messages(gmail)
    if not messages:
        return

    logger.info(f"{len(messages)} new email(s) found")
    for msg in messages:
        logger.info(f"From: {msg['sender']}  |  Subject: {msg['subject']}")

        replied = False
        reply_text = ""

        # Decide whether this email gets an auto-reply (we log it either way).
        if is_own_email(msg["sender"]):
            logger.info("Own email — logging only, no reply.")
        elif should_skip_sender(msg["sender"]):
            logger.info("Automated/no-reply sender — logging only, no reply.")
        else:
            logger.info("Generating reply with Claude...")
            reply_text = generate_reply(
                sender=msg["sender"],
                subject=msg["subject"],
                email_body=msg["body"],
            )
            if SEND_REPLIES:
                send_reply(gmail, msg, reply_text)
                mark_as_read(gmail, msg["id"])
                replied = True
                logger.info("Reply sent.")
            else:
                logger.info("[DRY RUN — set SEND_REPLIES=1 in .env to actually send]")
                logger.info(f"Proposed reply:\n{reply_text}\n")

        # Log every received email to the spreadsheet (never let this crash the loop).
        try:
            append_email_row(sheets, sheet_id, msg, replied, reply_text)
            logger.info("Logged to Google Sheet.")
        except Exception as e:
            logger.error(f"Failed to log to sheet: {e}")


def main():
    logger.info("Authorizing with Google (browser opens on first run)...")
    creds = get_credentials()
    gmail = build_gmail_service(creds)
    sheets = build_sheets_service(creds)
    sheet_id = get_or_create_spreadsheet(sheets)

    logger.info("Gmail auto-reply + Sheets logger started. Press Ctrl+C to stop.")
    logger.info(f"Logging emails to: {sheet_url(sheet_id)}")
    logger.info(f"Checking for new emails every {POLL_INTERVAL_SECONDS} seconds...")
    if not SEND_REPLIES:
        logger.info("Running in DRY-RUN mode (no emails will be sent).")

    while True:
        try:
            process_emails(gmail, sheets, sheet_id)
        except Exception as e:
            logger.error(f"Error: {e}")
        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
