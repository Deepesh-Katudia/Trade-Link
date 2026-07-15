"""Read-only Gmail diagnostic: which account am I on, and where are the
Brink's import emails? Prints the authenticated address and how many messages
match a few widening queries, plus the 10 most recent inbox messages.

Changes nothing. Run:  python scripts/diagnose_gmail.py
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

load_dotenv(BASE_DIR / ".env")

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]


def _count(svc, query: str) -> int:
    resp = svc.users().messages().list(userId="me", q=query).execute()
    return len(resp.get("messages", []))


def main() -> None:
    token_path = os.getenv("GMAIL_TOKEN_PATH", "./gmail_token.json")
    creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    svc = build("gmail", "v1", credentials=creds)

    profile = svc.users().getProfile(userId="me").execute()
    print(f"Authenticated as: {profile.get('emailAddress')}")
    print(f"Total messages in this mailbox: {profile.get('messagesTotal')}\n")

    import_sender = os.getenv("IMPORT_SENDER", "hk.djimport@brinks.com")
    queries = {
        "exact bot query":                 f"from:{import_sender} label:inbox -label:tradelink/processed",
        f"from:{import_sender} (any folder)": f"from:{import_sender}",
        "from anyone @brinks.com":          "from:brinks.com",
        "already-processed (labelled)":     "label:tradelink/processed",
        "inbox w/ attachment, last 60d":    "in:inbox has:attachment newer_than:60d",
    }
    print("Match counts (capped at 100):")
    for name, q in queries.items():
        print(f"  {_count(svc, q):>3}   {name}")
        print(f"        query: {q}")

    print("\nMost recent 10 inbox messages (to eyeball the real sender addresses):")
    resp = svc.users().messages().list(userId="me", q="in:inbox", maxResults=10).execute()
    for m in resp.get("messages", []):
        md = svc.users().messages().get(
            userId="me", id=m["id"], format="metadata",
            metadataHeaders=["From", "Subject"],
        ).execute()
        h = {x["name"]: x["value"] for x in md["payload"]["headers"]}
        sender = h.get("From", "")[:45]
        subject = h.get("Subject", "")[:55]
        print(f"  From: {sender:<45}  Subj: {subject}")


if __name__ == "__main__":
    main()
