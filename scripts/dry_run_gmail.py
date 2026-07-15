"""Dry-run harness for the Gmail -> parse half of the pipeline.

What it does:
  1. Authenticates with Gmail (opens a browser on first run, then reuses the
     saved token).
  2. Searches for Brink's IMPORT emails (same query the real bot uses).
  3. Parses each one to ImportData and prints the extracted fields.

What it deliberately does NOT do (safe to run against the real inbox):
  - No Gmail labels are changed (does not mark anything processed/failed).
  - No Tradelink browser automation runs.
  - The export path is skipped entirely (no attachments downloaded).

Run from anywhere:  python scripts/dry_run_gmail.py
"""
import os
import sys
from pathlib import Path

# Make the project root importable no matter where this is launched from.
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv

from modules.gmail_monitor import GmailMonitor
from modules import import_parser
from modules.models import ParseError

load_dotenv(BASE_DIR / ".env")


def _env(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise SystemExit(f"Missing required .env variable: {key}")
    return val


def main() -> None:
    print("Authenticating with Gmail (a browser window may open on first run)...")
    monitor = GmailMonitor(
        credentials_path=_env("GMAIL_CREDENTIALS_PATH"),
        token_path=_env("GMAIL_TOKEN_PATH"),
        import_sender=_env("IMPORT_SENDER"),
        # Not used by the import-only search below, but the constructor needs it.
        export_subject_keyword=os.getenv("EXPORT_SUBJECT_KEYWORD", "USA export"),
    )
    print("Authenticated.\n")

    import_sender = _env("IMPORT_SENDER")
    print(f"Searching for import emails from: {import_sender}\n")

    # Import-only, read-only: skips the export path and downloads no attachments.
    emails = monitor._search_import_emails()

    if not emails:
        print("No import trigger emails found.")
        print("Check that a Brink's email is in the inbox and is not already")
        print("labelled 'tradelink/processed'.")
        return

    print(f"Found {len(emails)} import email(s).\n")
    for i, email in enumerate(emails, 1):
        print(f"---- Email {i}  (id={email.id}) ----")
        print(f"   From:    {email.sender}")
        print(f"   Subject: {email.subject}")
        try:
            data = import_parser.parse(email.body)
        except ParseError as exc:
            print(f"   PARSE FAILED: {exc}")
            print("   ----- raw body (for pattern debugging) -----")
            print(email.body)
            print("   --------------------------------------------\n")
            continue
        print("   Parsed OK:")
        print(f"      flight_number : {data.flight_number}")
        print(f"      arrival_date  : {data.arrival_date}")
        print(f"      mawb          : {data.mawb}")
        print(f"      hawb          : {data.hawb}")
        print(f"      packages      : {data.packages}")
        print(f"      quantity_grm  : {data.quantity_grm}")
        print(f"      cif_value_usd : {data.cif_value_usd}")
        print()

    print("Dry run complete. Nothing was labelled, filled, or sent.")


if __name__ == "__main__":
    main()
