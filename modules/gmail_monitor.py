import base64
import os
import tempfile
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from modules.models import TriggerEmail

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
_LABEL_PROCESSED = "tradelink/processed"
_LABEL_FAILED = "tradelink/failed"


class GmailMonitor:
    def __init__(
        self,
        credentials_path: str,
        token_path: str,
        import_sender: str,
        export_subject_keyword: str,
    ):
        self._credentials_path = credentials_path
        self._token_path = token_path
        self._import_sender = import_sender
        self._export_subject_keyword = export_subject_keyword
        self._service = self._authenticate()
        self._label_ids = self._ensure_labels()

    def _authenticate(self):
        creds = None
        if Path(self._token_path).exists():
            creds = Credentials.from_authorized_user_file(self._token_path, SCOPES)
        if not creds or not creds.valid:
            creds = self._refresh_or_authorize(creds)
            with open(self._token_path, "w") as f:
                f.write(creds.to_json())
        return build("gmail", "v1", credentials=creds)

    def _refresh_or_authorize(self, creds):
        """Refresh the saved token, falling back to a full browser consent flow
        if the refresh token is expired or revoked. Google expires refresh tokens
        after 7 days while the OAuth app is in 'Testing' publishing status."""
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                return creds
            except RefreshError:
                pass
        flow = InstalledAppFlow.from_client_secrets_file(
            self._credentials_path, SCOPES
        )
        return flow.run_local_server(port=0)

    def _ensure_labels(self) -> dict:
        existing = self._service.users().labels().list(userId="me").execute()
        label_map = {l["name"]: l["id"] for l in existing.get("labels", [])}
        ids = {}
        for name in [_LABEL_PROCESSED, _LABEL_FAILED]:
            if name not in label_map:
                created = self._service.users().labels().create(
                    userId="me", body={"name": name}
                ).execute()
                ids[name] = created["id"]
            else:
                ids[name] = label_map[name]
        return ids

    def get_trigger_emails(self) -> list[TriggerEmail]:
        results = []
        results.extend(self._search_import_emails())
        results.extend(self._search_export_emails())
        return results

    def _search_import_emails(self) -> list[TriggerEmail]:
        query = f"from:{self._import_sender} label:inbox -label:tradelink/processed"
        return self._fetch_emails(query, "IMPORT")

    def _search_export_emails(self) -> list[TriggerEmail]:
        keyword = self._export_subject_keyword
        query = f'subject:"{keyword}" has:attachment label:inbox -label:tradelink/processed'
        return self._fetch_emails(query, "EXPORT")

    def _fetch_emails(self, query: str, email_type: str) -> list[TriggerEmail]:
        response = self._service.users().messages().list(
            userId="me", q=query
        ).execute()
        messages = response.get("messages", [])
        results = []
        for msg_ref in messages:
            msg = self._service.users().messages().get(
                userId="me", id=msg_ref["id"], format="full"
            ).execute()
            body = self._extract_body(msg)
            attachments = []
            if email_type == "EXPORT":
                attachments = self._download_attachments(msg)
            headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
            results.append(TriggerEmail(
                id=msg["id"],
                email_type=email_type,
                body=body,
                attachments=attachments,
                sender=headers.get("From", ""),
                subject=headers.get("Subject", ""),
            ))
        return results

    def _extract_body(self, msg: dict) -> str:
        payload = msg["payload"]
        if "parts" in payload:
            found = self._find_plain_text_part(payload["parts"])
            if found is not None:
                return found
        data = payload["body"].get("data", "")
        return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

    def _find_plain_text_part(self, parts: list) -> str | None:
        """Depth-first search for a text/plain part, recursing into any
        nested multipart parts (e.g. multipart/alternative inside multipart/mixed)."""
        for part in parts:
            if part.get("mimeType") == "text/plain":
                data = part["body"].get("data", "")
                return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
            if "parts" in part:
                found = self._find_plain_text_part(part["parts"])
                if found is not None:
                    return found
        return None

    def _download_attachments(self, msg: dict) -> list[str]:
        paths = []
        for part in msg["payload"].get("parts", []):
            filename = part.get("filename", "")
            if not filename:
                continue
            attachment_id = part["body"].get("attachmentId")
            if not attachment_id:
                continue
            attachment = self._service.users().messages().attachments().get(
                userId="me", messageId=msg["id"], id=attachment_id
            ).execute()
            data = base64.urlsafe_b64decode(attachment["data"])
            name_lower = filename.lower()
            prefix = "awb_" if "awb" in name_lower else "invoice_"
            suffix = Path(filename).suffix or ".pdf"
            tmp = tempfile.NamedTemporaryFile(
                prefix=prefix, suffix=suffix, delete=False
            )
            tmp.write(data)
            tmp.close()
            paths.append(tmp.name)
        return paths

    def label_processed(self, email_id: str) -> None:
        self._apply_label(email_id, self._label_ids[_LABEL_PROCESSED])

    def label_failed(self, email_id: str) -> None:
        self._apply_label(email_id, self._label_ids[_LABEL_FAILED])

    def _apply_label(self, email_id: str, label_id: str) -> None:
        self._service.users().messages().modify(
            userId="me",
            id=email_id,
            body={"addLabelIds": [label_id], "removeLabelIds": ["INBOX"]},
        ).execute()
