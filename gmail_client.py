import base64
import logging
import os
import re
import socket
import ssl
import time

# Google may return a narrower-but-equivalent scope set; don't treat that as fatal.
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
from email.mime.text import MIMEText
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Transient connection errors worth retrying (common behind VPNs/proxies).
_TRANSIENT_ERRORS = (ssl.SSLError, socket.error, socket.timeout, ConnectionError, OSError)


def _execute(request, attempts: int = 4):
    """Execute a Gmail API request, retrying transient network errors with backoff."""
    for attempt in range(1, attempts + 1):
        try:
            return request.execute()
        except _TRANSIENT_ERRORS as e:
            if attempt == attempts:
                raise
            wait = 2 ** (attempt - 1)  # 1s, 2s, 4s
            logger.warning(f"Transient error ({e}); retry {attempt}/{attempts - 1} in {wait}s")
            time.sleep(wait)

from config import (
    YOUR_EMAIL,
    CREDENTIALS_FILE,
    TOKEN_FILE,
    LAST_HISTORY_FILE,
    SCOPES,
)

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Auth                                                                         #
# --------------------------------------------------------------------------- #
def get_credentials() -> Credentials:
    """Return authorized OAuth credentials, running the consent flow once.

    Shared by both the Gmail and Sheets services. If the cached token is missing
    the required scopes (e.g. Sheets was just added), the consent flow re-runs.
    """
    creds: Optional[Credentials] = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # has_scopes() catches the case where we added a new scope since last consent.
    scopes_ok = creds is not None and creds.has_scopes(SCOPES)

    if not creds or not creds.valid or not scopes_ok:
        if creds and creds.expired and creds.refresh_token and scopes_ok:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            # Opens the browser for the one-time consent on this PC.
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return creds


def build_gmail_service(creds: Optional[Credentials] = None):
    if creds is None:
        creds = get_credentials()
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


# Backwards-compatible alias used by test_pipeline.py / authorize.py.
def get_service():
    return build_gmail_service()


# --------------------------------------------------------------------------- #
# History tracking                                                            #
# --------------------------------------------------------------------------- #
def save_last_history(history_id: str) -> None:
    with open(LAST_HISTORY_FILE, "w") as f:
        f.write(str(history_id))


def load_last_history() -> Optional[str]:
    try:
        with open(LAST_HISTORY_FILE, "r") as f:
            return f.read().strip() or None
    except FileNotFoundError:
        return None


def init_history(service) -> str:
    """Record the current mailbox historyId so we only react to mail after now."""
    profile = _execute(service.users().getProfile(userId="me"))
    hid = str(profile["historyId"])
    save_last_history(hid)
    return hid


# --------------------------------------------------------------------------- #
# Reading new mail                                                            #
# --------------------------------------------------------------------------- #
def _header(headers: list[dict], name: str) -> str:
    name = name.lower()
    for h in headers:
        if h.get("name", "").lower() == name:
            return h.get("value", "")
    return ""


def _decode_part(data: str) -> str:
    return base64.urlsafe_b64decode(data.encode("utf-8")).decode("utf-8", errors="replace")


def _extract_body(payload: dict) -> str:
    """Walk the MIME tree and return the best text representation."""
    plain, html = "", ""

    def walk(part: dict) -> None:
        nonlocal plain, html
        mime = part.get("mimeType", "")
        body = part.get("body", {})
        data = body.get("data")
        if mime == "text/plain" and data and not plain:
            plain = _decode_part(data)
        elif mime == "text/html" and data and not html:
            html = _decode_part(data)
        for sub in part.get("parts", []) or []:
            walk(sub)

    walk(payload)

    if plain.strip():
        return plain.strip()
    if html.strip():
        text = re.sub(r"<[^>]+>", " ", html)
        text = (
            text.replace("&nbsp;", " ")
            .replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
        )
        return re.sub(r"\s+", " ", text).strip()
    return ""


def get_message_details(service, msg_id: str) -> dict:
    msg = _execute(
        service.users().messages().get(userId="me", id=msg_id, format="full")
    )
    headers = msg.get("payload", {}).get("headers", [])
    return {
        "id": msg_id,
        "thread_id": msg.get("threadId", ""),
        "sender": _header(headers, "From"),
        "to": _header(headers, "To"),
        "date": _header(headers, "Date"),
        "subject": _header(headers, "Subject") or "(no subject)",
        "message_id": _header(headers, "Message-ID"),
        "references": _header(headers, "References"),
        "label_ids": msg.get("labelIds", []),
        "body": _extract_body(msg.get("payload", {})),
    }


def get_new_messages(service) -> list[dict]:
    """Return inbox messages added since the last processed historyId."""
    last = load_last_history()
    if last is None:
        init_history(service)
        return []

    new_ids: list[str] = []
    latest_history = last
    page_token = None

    try:
        while True:
            resp = _execute(
                service.users().history().list(
                    userId="me",
                    startHistoryId=last,
                    historyTypes=["messageAdded"],
                    pageToken=page_token,
                )
            )
            latest_history = str(resp.get("historyId", latest_history))
            for record in resp.get("history", []):
                for added in record.get("messagesAdded", []):
                    m = added.get("message", {})
                    labels = m.get("labelIds", [])
                    if "INBOX" not in labels:
                        continue
                    if "SENT" in labels or "DRAFT" in labels:
                        continue
                    if m["id"] not in new_ids:
                        new_ids.append(m["id"])
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
    except HttpError as e:
        if e.resp.status == 404:
            # historyId too old / expired — reset to "now" and skip this round.
            logger.warning("History expired; reinitializing from current mailbox.")
            init_history(service)
            return []
        raise

    messages = [get_message_details(service, mid) for mid in new_ids]
    save_last_history(latest_history)
    return messages


# --------------------------------------------------------------------------- #
# Sending replies                                                             #
# --------------------------------------------------------------------------- #
def send_reply(service, msg_info: dict, reply_body: str) -> None:
    to_addr = extract_email_address(msg_info["sender"])
    subject = msg_info["subject"]
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"

    mime = MIMEText(reply_body, "plain", "utf-8")
    mime["To"] = to_addr
    mime["From"] = YOUR_EMAIL
    mime["Subject"] = subject
    if msg_info.get("message_id"):
        mime["In-Reply-To"] = msg_info["message_id"]
        refs = f"{msg_info.get('references', '')} {msg_info['message_id']}".strip()
        mime["References"] = refs

    raw = base64.urlsafe_b64encode(mime.as_bytes()).decode("utf-8")
    body = {"raw": raw}
    if msg_info.get("thread_id"):
        body["threadId"] = msg_info["thread_id"]

    _execute(service.users().messages().send(userId="me", body=body))
    logger.info(f"Reply sent to {to_addr}")


def mark_as_read(service, msg_id: str) -> None:
    _execute(
        service.users().messages().modify(
            userId="me", id=msg_id, body={"removeLabelIds": ["UNREAD"]}
        )
    )


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def extract_email_address(full_address: str) -> str:
    match = re.search(r"<(.+?)>", full_address)
    return match.group(1).strip().lower() if match else full_address.strip().lower()


def is_own_email(sender: str) -> bool:
    return extract_email_address(sender) == YOUR_EMAIL


# Senders we should never auto-reply to (automated / no-reply mail).
_NO_REPLY_PATTERNS = ("no-reply", "noreply", "no_reply", "donotreply", "do-not-reply", "mailer-daemon")


def should_skip_sender(sender: str) -> bool:
    addr = extract_email_address(sender)
    return any(p in addr for p in _NO_REPLY_PATTERNS)
