import base64
import json
import pytest
from unittest.mock import MagicMock, patch, mock_open, call
from google.auth.exceptions import RefreshError
from modules.gmail_monitor import GmailMonitor, _LABEL_PROCESSED, _LABEL_FAILED


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode()


def _make_service_mock(
    labels=None,
    import_messages=None,
    export_messages=None,
    full_import_msg=None,
    full_export_msg=None,
    attachment_data=None,
):
    svc = MagicMock()
    # labels list
    svc.users().labels().list().execute.return_value = {
        "labels": labels or []
    }
    svc.users().labels().create().execute.return_value = {
        "id": "label_new", "name": "new"
    }
    # messages list
    def list_side_effect(userId, q):
        mock = MagicMock()
        if "brinks" in q:
            mock.execute.return_value = {"messages": import_messages or []}
        else:
            mock.execute.return_value = {"messages": export_messages or []}
        return mock

    svc.users().messages().list.side_effect = list_side_effect

    # messages get
    def get_side_effect(userId, id, format):
        mock = MagicMock()
        if id == "import_id":
            mock.execute.return_value = full_import_msg or {}
        else:
            mock.execute.return_value = full_export_msg or {}
        return mock

    svc.users().messages().get.side_effect = get_side_effect

    # attachments get
    if attachment_data:
        svc.users().messages().attachments().get().execute.return_value = {
            "data": base64.urlsafe_b64encode(attachment_data).decode()
        }

    return svc


SAMPLE_IMPORT_MSG = {
    "id": "import_id",
    "payload": {
        "headers": [
            {"name": "From", "value": "hk.djimport@brinks.com"},
            {"name": "Subject", "value": "Import notification"},
        ],
        "mimeType": "text/plain",
        "body": {"data": _b64("MAWB: 16011237763 HAWB: 99014671116")},
        "parts": [],
    }
}

SAMPLE_EXPORT_MSG = {
    "id": "export_id",
    "payload": {
        "headers": [
            {"name": "From", "value": "sender@example.com"},
            {"name": "Subject", "value": "USA export documents"},
        ],
        "mimeType": "multipart/mixed",
        "body": {},
        "parts": [
            {
                "mimeType": "text/plain",
                "filename": "",
                "body": {"data": _b64("Export email body")},
            },
            {
                "mimeType": "application/pdf",
                "filename": "AWB_doc.pdf",
                "body": {"attachmentId": "attach_awb"},
            },
            {
                "mimeType": "application/pdf",
                "filename": "Invoice_DW013.pdf",
                "body": {"attachmentId": "attach_inv"},
            },
        ],
    }
}


@pytest.fixture
def monitor(tmp_path):
    token_path = str(tmp_path / "token.json")
    creds_path = str(tmp_path / "creds.json")
    with patch("modules.gmail_monitor.Path") as mock_path_cls, \
         patch("modules.gmail_monitor.Credentials") as mock_creds_cls, \
         patch("modules.gmail_monitor.build") as mock_build:

        mock_path_cls.return_value.exists.return_value = True
        mock_creds = MagicMock()
        mock_creds.valid = True
        mock_creds_cls.from_authorized_user_file.return_value = mock_creds
        mock_service = _make_service_mock(
            labels=[
                {"name": _LABEL_PROCESSED, "id": "label_proc"},
                {"name": _LABEL_FAILED, "id": "label_fail"},
            ]
        )
        mock_build.return_value = mock_service

        m = GmailMonitor(creds_path, token_path, "hk.djimport@brinks.com", "USA export")
        m._service = mock_service
        m._label_ids = {_LABEL_PROCESSED: "label_proc", _LABEL_FAILED: "label_fail"}
        return m


def test_get_trigger_emails_returns_import_email(monitor):
    monitor._service.users().messages().list.side_effect = None
    import_list_mock = MagicMock()
    import_list_mock.execute.return_value = {"messages": [{"id": "import_id"}]}
    export_list_mock = MagicMock()
    export_list_mock.execute.return_value = {"messages": []}
    monitor._service.users().messages().list.side_effect = [import_list_mock, export_list_mock]

    monitor._service.users().messages().get.side_effect = None
    get_mock = MagicMock()
    get_mock.execute.return_value = SAMPLE_IMPORT_MSG
    monitor._service.users().messages().get.return_value = get_mock

    emails = monitor.get_trigger_emails()
    assert len(emails) == 1
    assert emails[0].email_type == "IMPORT"
    assert emails[0].id == "import_id"


def test_import_email_body_decoded(monitor):
    monitor._service.users().messages().list.side_effect = None
    import_list_mock = MagicMock()
    import_list_mock.execute.return_value = {"messages": [{"id": "import_id"}]}
    export_list_mock = MagicMock()
    export_list_mock.execute.return_value = {"messages": []}
    monitor._service.users().messages().list.side_effect = [import_list_mock, export_list_mock]

    monitor._service.users().messages().get.side_effect = None
    get_mock = MagicMock()
    get_mock.execute.return_value = SAMPLE_IMPORT_MSG
    monitor._service.users().messages().get.return_value = get_mock

    emails = monitor.get_trigger_emails()
    assert "MAWB" in emails[0].body


def test_import_email_has_no_attachments(monitor):
    monitor._service.users().messages().list.side_effect = None
    import_list_mock = MagicMock()
    import_list_mock.execute.return_value = {"messages": [{"id": "import_id"}]}
    export_list_mock = MagicMock()
    export_list_mock.execute.return_value = {"messages": []}
    monitor._service.users().messages().list.side_effect = [import_list_mock, export_list_mock]

    monitor._service.users().messages().get.side_effect = None
    get_mock = MagicMock()
    get_mock.execute.return_value = SAMPLE_IMPORT_MSG
    monitor._service.users().messages().get.return_value = get_mock

    emails = monitor.get_trigger_emails()
    assert emails[0].attachments == []


def test_export_email_downloads_two_attachments(monitor, tmp_path):
    monitor._service.users().messages().list.side_effect = None
    import_list_mock = MagicMock()
    import_list_mock.execute.return_value = {"messages": []}
    export_list_mock = MagicMock()
    export_list_mock.execute.return_value = {"messages": [{"id": "export_id"}]}
    monitor._service.users().messages().list.side_effect = [import_list_mock, export_list_mock]

    monitor._service.users().messages().get.side_effect = None
    get_mock = MagicMock()
    get_mock.execute.return_value = SAMPLE_EXPORT_MSG
    monitor._service.users().messages().get.return_value = get_mock

    attach_mock = MagicMock()
    attach_mock.execute.return_value = {
        "data": base64.urlsafe_b64encode(b"%PDF-stub").decode()
    }
    monitor._service.users().messages().attachments().get.return_value = attach_mock

    emails = monitor.get_trigger_emails()
    assert emails[0].email_type == "EXPORT"
    assert len(emails[0].attachments) == 2


def test_awb_attachment_prefixed_awb(monitor):
    monitor._service.users().messages().list.side_effect = None
    import_list_mock = MagicMock()
    import_list_mock.execute.return_value = {"messages": []}
    export_list_mock = MagicMock()
    export_list_mock.execute.return_value = {"messages": [{"id": "export_id"}]}
    monitor._service.users().messages().list.side_effect = [import_list_mock, export_list_mock]

    monitor._service.users().messages().get.side_effect = None
    get_mock = MagicMock()
    get_mock.execute.return_value = SAMPLE_EXPORT_MSG
    monitor._service.users().messages().get.return_value = get_mock

    attach_mock = MagicMock()
    attach_mock.execute.return_value = {
        "data": base64.urlsafe_b64encode(b"%PDF-stub").decode()
    }
    monitor._service.users().messages().attachments().get.return_value = attach_mock

    emails = monitor.get_trigger_emails()
    paths = emails[0].attachments
    awb_paths = [p for p in paths if "awb_" in p.lower()]
    assert len(awb_paths) == 1


NESTED_MULTIPART_EXPORT_MSG = {
    "id": "export_id",
    "payload": {
        "headers": [
            {"name": "From", "value": "sender@example.com"},
            {"name": "Subject", "value": "USA export documents"},
        ],
        "mimeType": "multipart/mixed",
        "body": {},
        "parts": [
            {
                # Nested multipart/alternative container — no mimeType match at
                # this level, plain text is one level deeper.
                "mimeType": "multipart/alternative",
                "body": {},
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "filename": "",
                        "body": {"data": _b64("Nested export email body")},
                    },
                    {
                        "mimeType": "text/html",
                        "filename": "",
                        "body": {"data": _b64("<p>Nested export email body</p>")},
                    },
                ],
            },
            {
                "mimeType": "application/pdf",
                "filename": "AWB_doc.pdf",
                "body": {"attachmentId": "attach_awb"},
            },
            {
                "mimeType": "application/pdf",
                "filename": "Invoice_DW013.pdf",
                "body": {"attachmentId": "attach_inv"},
            },
        ],
    }
}


def test_extract_body_recurses_into_nested_multipart(monitor):
    body = monitor._extract_body(NESTED_MULTIPART_EXPORT_MSG)
    assert body == "Nested export email body"


def test_get_trigger_emails_finds_body_in_nested_multipart(monitor):
    monitor._service.users().messages().list.side_effect = None
    import_list_mock = MagicMock()
    import_list_mock.execute.return_value = {"messages": []}
    export_list_mock = MagicMock()
    export_list_mock.execute.return_value = {"messages": [{"id": "export_id"}]}
    monitor._service.users().messages().list.side_effect = [import_list_mock, export_list_mock]

    monitor._service.users().messages().get.side_effect = None
    get_mock = MagicMock()
    get_mock.execute.return_value = NESTED_MULTIPART_EXPORT_MSG
    monitor._service.users().messages().get.return_value = get_mock

    attach_mock = MagicMock()
    attach_mock.execute.return_value = {
        "data": base64.urlsafe_b64encode(b"%PDF-stub").decode()
    }
    monitor._service.users().messages().attachments().get.return_value = attach_mock

    emails = monitor.get_trigger_emails()
    assert emails[0].body == "Nested export email body"


def test_label_processed_adds_label(monitor):
    monitor.label_processed("some_email_id")
    monitor._service.users().messages().modify.assert_called_once_with(
        userId="me",
        id="some_email_id",
        body={"addLabelIds": ["label_proc"], "removeLabelIds": ["INBOX"]},
    )


def test_label_failed_adds_label(monitor):
    monitor.label_failed("some_email_id")
    monitor._service.users().messages().modify.assert_called_once_with(
        userId="me",
        id="some_email_id",
        body={"addLabelIds": ["label_fail"], "removeLabelIds": ["INBOX"]},
    )


def test_ensure_labels_creates_missing_labels(tmp_path):
    creds_path = str(tmp_path / "creds.json")
    token_path = str(tmp_path / "token.json")

    with patch("modules.gmail_monitor.Path") as mock_path_cls, \
         patch("modules.gmail_monitor.Credentials") as mock_creds_cls, \
         patch("modules.gmail_monitor.build") as mock_build:

        mock_path_cls.return_value.exists.return_value = True
        mock_creds = MagicMock()
        mock_creds.valid = True
        mock_creds_cls.from_authorized_user_file.return_value = mock_creds

        mock_service = MagicMock()
        mock_service.users().labels().list().execute.return_value = {"labels": []}
        mock_service.users().labels().create().execute.side_effect = [
            {"id": "new_proc", "name": _LABEL_PROCESSED},
            {"id": "new_fail", "name": _LABEL_FAILED},
        ]
        mock_build.return_value = mock_service

        m = GmailMonitor(creds_path, token_path, "brinks@test.com", "USA export")
        assert _LABEL_PROCESSED in m._label_ids
        assert _LABEL_FAILED in m._label_ids


def _auth_patches(saved_creds):
    """Patch the auth collaborators, seeding the token file with saved_creds."""
    return (
        patch("modules.gmail_monitor.Path"),
        patch("modules.gmail_monitor.Credentials"),
        patch("modules.gmail_monitor.InstalledAppFlow"),
        patch("modules.gmail_monitor.build"),
    )


def _expired_creds():
    creds = MagicMock()
    creds.valid = False
    creds.expired = True
    creds.refresh_token = "stale_refresh_token"
    creds.to_json.return_value = "{}"
    return creds


def test_revoked_refresh_token_falls_back_to_browser_consent_flow(tmp_path):
    """A refresh token revoked by Google (routine while the OAuth app is in
    'Testing' status, where refresh tokens die after 7 days) must trigger a new
    consent flow rather than crashing the poll cycle."""
    p_path, p_creds, p_flow, p_build = _auth_patches(None)
    with p_path as mock_path_cls, p_creds as mock_creds_cls, \
         p_flow as mock_flow_cls, p_build, patch("builtins.open", mock_open()):

        mock_path_cls.return_value.exists.return_value = True
        stale = _expired_creds()
        stale.refresh.side_effect = RefreshError("Token has been expired or revoked.")
        mock_creds_cls.from_authorized_user_file.return_value = stale

        fresh = MagicMock(valid=True)
        fresh.to_json.return_value = '{"token": "fresh"}'
        mock_flow_cls.from_client_secrets_file.return_value.run_local_server.return_value = fresh

        m = GmailMonitor.__new__(GmailMonitor)
        m._credentials_path = str(tmp_path / "creds.json")
        m._token_path = str(tmp_path / "token.json")
        m._authenticate()

        mock_flow_cls.from_client_secrets_file.return_value.run_local_server.assert_called_once()


def test_live_refresh_token_is_reused_without_browser_flow(tmp_path):
    p_path, p_creds, p_flow, p_build = _auth_patches(None)
    with p_path as mock_path_cls, p_creds as mock_creds_cls, \
         p_flow as mock_flow_cls, p_build, patch("builtins.open", mock_open()):

        mock_path_cls.return_value.exists.return_value = True
        creds = _expired_creds()
        creds.refresh.return_value = None
        mock_creds_cls.from_authorized_user_file.return_value = creds

        m = GmailMonitor.__new__(GmailMonitor)
        m._credentials_path = str(tmp_path / "creds.json")
        m._token_path = str(tmp_path / "token.json")
        m._authenticate()

        creds.refresh.assert_called_once()
        mock_flow_cls.from_client_secrets_file.assert_not_called()
