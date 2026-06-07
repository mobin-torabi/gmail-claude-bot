"""Smoke test: connect, read the latest inbox email, generate a Claude reply.
Does NOT send anything. Run:  py test_pipeline.py
"""
import sys

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from gmail_client import get_service, get_message_details
from claude_reply import generate_reply

service = get_service()
profile = service.users().getProfile(userId="me").execute()
print(f"Connected as: {profile['emailAddress']}")
print(f"Total messages in mailbox: {profile.get('messagesTotal')}")

resp = (
    service.users()
    .messages()
    .list(userId="me", labelIds=["INBOX"], maxResults=1)
    .execute()
)
msgs = resp.get("messages", [])
if not msgs:
    print("Inbox is empty — nothing to test against.")
    raise SystemExit(0)

details = get_message_details(service, msgs[0]["id"])
print("\n--- Latest inbox email ---")
print(f"From:    {details['sender']}")
print(f"Subject: {details['subject']}")
print(f"Body (first 300 chars):\n{details['body'][:300]}")

print("\n--- Generating reply with Claude (this may take a moment) ---")
reply = generate_reply(details["sender"], details["subject"], details["body"])
print(reply)
print("\n--- OK: full pipeline works (no email was sent) ---")
