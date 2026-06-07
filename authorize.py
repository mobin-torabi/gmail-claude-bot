"""One-time helper: run the OAuth consent flow and cache the token.

Run with:  py authorize.py
A browser window opens; sign in as the Gmail account and approve access.
On success, token.json is written and the listener can run unattended.
"""
from gmail_client import get_service

if __name__ == "__main__":
    service = get_service()
    profile = service.users().getProfile(userId="me").execute()
    print(f"\nAuthorized successfully as: {profile['emailAddress']}")
    print("token.json saved. You can now run:  py main.py")
