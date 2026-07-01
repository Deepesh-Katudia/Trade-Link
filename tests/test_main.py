import pytest
from unittest.mock import patch, MagicMock, call
from modules.models import TriggerEmail, ImportData, ExportData, ParseError


def _make_import_email():
    return TriggerEmail(
        id="msg1", email_type="IMPORT",
        body="MAWB: 16011237763", attachments=[],
        sender="hk.djimport@brinks.com", subject="BOM Import",
    )


def _make_export_email():
    return TriggerEmail(
        id="msg2", email_type="EXPORT",
        body="", attachments=["awb_doc.pdf", "invoice_doc.pdf"],
        sender="exports@brinks.com", subject="USA export June",
    )


def _import_data():
    return ImportData(
        flight_number="CX660", arrival_date="2026-06-19",
        mawb="160-11237763", hawb="99014671116",
        packages=1, quantity_grm=4330, cif_value_hkd=54058.45, ref_number="",
    )


def _export_data():
    return ExportData(
        mawb="724-88029675", hawb="34053672696",
        flight_number="LX139", departure_date="2026-06-20",
        fob_value_hkd=78234.00, packages="15 PK",
        customer_ref="DW-INV013", quantity_ctm=42.73,
    )


@patch.dict("os.environ", {
    "TRADELINK_USERNAME": "user", "TRADELINK_PASSWORD": "pass",
    "GMAIL_CREDENTIALS_PATH": "creds.json", "GMAIL_TOKEN_PATH": "token.json",
    "TWILIO_ACCOUNT_SID": "ACfake", "TWILIO_AUTH_TOKEN": "token",
    "TWILIO_WHATSAPP_FROM": "whatsapp:+1", "TWILIO_WHATSAPP_TO": "whatsapp:+852",
    "EXCHANGE_RATE_API_KEY": "key", "FALLBACK_USD_HKD_RATE": "7.85",
    "IMPORT_SENDER": "hk.djimport@brinks.com", "EXPORT_SUBJECT_KEYWORD": "USA export",
    "POLL_INTERVAL_MINUTES": "15",
})
def test_poll_gmail_processes_import_email_and_labels_on_success():
    with patch("main.GmailMonitor") as MockMonitor, \
         patch("main.import_parser.parse", return_value=_import_data()), \
         patch("main.tradelink_bot.process_import", return_value=("UDR001", "ZI/IMP/13/26-27")), \
         patch("main.notifier.send_success"), \
         patch("main.utils.log_csv"), \
         patch("main.utils.fetch_usd_to_hkd_rate", return_value=7.77):

        mock_monitor = MagicMock()
        MockMonitor.return_value = mock_monitor
        mock_monitor.get_trigger_emails.return_value = [_make_import_email()]

        from main import poll_gmail
        poll_gmail()

        mock_monitor.label_processed.assert_called_once_with("msg1")


@patch.dict("os.environ", {
    "TRADELINK_USERNAME": "user", "TRADELINK_PASSWORD": "pass",
    "GMAIL_CREDENTIALS_PATH": "creds.json", "GMAIL_TOKEN_PATH": "token.json",
    "TWILIO_ACCOUNT_SID": "ACfake", "TWILIO_AUTH_TOKEN": "token",
    "TWILIO_WHATSAPP_FROM": "whatsapp:+1", "TWILIO_WHATSAPP_TO": "whatsapp:+852",
    "EXCHANGE_RATE_API_KEY": "key", "FALLBACK_USD_HKD_RATE": "7.85",
    "IMPORT_SENDER": "hk.djimport@brinks.com", "EXPORT_SUBJECT_KEYWORD": "USA export",
    "POLL_INTERVAL_MINUTES": "15",
})
def test_poll_gmail_labels_email_on_parse_error():
    with patch("main.GmailMonitor") as MockMonitor, \
         patch("main.import_parser.parse", side_effect=ParseError("mawb")), \
         patch("main.notifier.send_error") as mock_err, \
         patch("main.utils.log_csv"), \
         patch("main.utils.fetch_usd_to_hkd_rate", return_value=7.77):

        mock_monitor = MagicMock()
        MockMonitor.return_value = mock_monitor
        mock_monitor.get_trigger_emails.return_value = [_make_import_email()]

        from main import poll_gmail
        poll_gmail()

        mock_monitor.label_failed.assert_called_once_with("msg1")
        mock_err.assert_called_once()


@patch.dict("os.environ", {
    "TRADELINK_USERNAME": "user", "TRADELINK_PASSWORD": "pass",
    "GMAIL_CREDENTIALS_PATH": "creds.json", "GMAIL_TOKEN_PATH": "token.json",
    "TWILIO_ACCOUNT_SID": "ACfake", "TWILIO_AUTH_TOKEN": "token",
    "TWILIO_WHATSAPP_FROM": "whatsapp:+1", "TWILIO_WHATSAPP_TO": "whatsapp:+852",
    "EXCHANGE_RATE_API_KEY": "key", "FALLBACK_USD_HKD_RATE": "7.85",
    "IMPORT_SENDER": "hk.djimport@brinks.com", "EXPORT_SUBJECT_KEYWORD": "USA export",
    "POLL_INTERVAL_MINUTES": "15",
})
def test_poll_gmail_processes_export_email_and_labels_on_success():
    with patch("main.GmailMonitor") as MockMonitor, \
         patch("main.export_parser.parse", return_value=_export_data()), \
         patch("main.tradelink_bot.process_export", return_value="UDR002"), \
         patch("main.notifier.send_success"), \
         patch("main.utils.log_csv"), \
         patch("main.utils.fetch_usd_to_hkd_rate", return_value=7.77):

        mock_monitor = MagicMock()
        MockMonitor.return_value = mock_monitor
        mock_monitor.get_trigger_emails.return_value = [_make_export_email()]

        from main import poll_gmail
        poll_gmail()

        mock_monitor.label_processed.assert_called_once_with("msg2")


@patch.dict("os.environ", {
    "TRADELINK_USERNAME": "user", "TRADELINK_PASSWORD": "pass",
    "GMAIL_CREDENTIALS_PATH": "creds.json", "GMAIL_TOKEN_PATH": "token.json",
    "TWILIO_ACCOUNT_SID": "ACfake", "TWILIO_AUTH_TOKEN": "token",
    "TWILIO_WHATSAPP_FROM": "whatsapp:+1", "TWILIO_WHATSAPP_TO": "whatsapp:+852",
    "EXCHANGE_RATE_API_KEY": "key", "FALLBACK_USD_HKD_RATE": "7.85",
    "IMPORT_SENDER": "hk.djimport@brinks.com", "EXPORT_SUBJECT_KEYWORD": "USA export",
    "POLL_INTERVAL_MINUTES": "15",
})
def test_poll_gmail_matches_attachments_by_basename_prefix_not_full_path():
    # Attachments are (1) listed invoice-first, reversed from the usual order, and
    # (2) placed under a temp directory whose own path contains the substring "awb"
    # (e.g. a Windows profile folder like "...\AppData\Local\awbtemp\...").
    # The OLD heuristic ("awb" in p.lower() over the full path) would have matched
    # the *invoice* file here because "awb" appears in the directory name, not the
    # filename — silently feeding the wrong document into export_parser.parse().
    # The NEW basename-prefix matching must pick correctly regardless of path noise
    # or attachment order.
    export_email = TriggerEmail(
        id="msg4", email_type="EXPORT",
        body="",
        attachments=[
            "/tmp/awbtemp/invoice_xyz123.pdf",
            "/tmp/awbtemp/awb_xyz123.pdf",
        ],
        sender="exports@brinks.com", subject="USA export June",
    )

    with patch("main.GmailMonitor") as MockMonitor, \
         patch("main.export_parser.parse", return_value=_export_data()) as mock_parse, \
         patch("main.tradelink_bot.process_export", return_value="UDR003"), \
         patch("main.notifier.send_success"), \
         patch("main.utils.log_csv"), \
         patch("main.utils.fetch_usd_to_hkd_rate", return_value=7.77):

        mock_monitor = MagicMock()
        MockMonitor.return_value = mock_monitor
        mock_monitor.get_trigger_emails.return_value = [export_email]

        from main import poll_gmail
        poll_gmail()

        mock_parse.assert_called_once_with(
            "/tmp/awbtemp/awb_xyz123.pdf",
            "/tmp/awbtemp/invoice_xyz123.pdf",
            usd_to_hkd=7.77,
        )
        mock_monitor.label_processed.assert_called_once_with("msg4")


@patch.dict("os.environ", {
    "TRADELINK_USERNAME": "user", "TRADELINK_PASSWORD": "pass",
    "GMAIL_CREDENTIALS_PATH": "creds.json", "GMAIL_TOKEN_PATH": "token.json",
    "TWILIO_ACCOUNT_SID": "ACfake", "TWILIO_AUTH_TOKEN": "token",
    "TWILIO_WHATSAPP_FROM": "whatsapp:+1", "TWILIO_WHATSAPP_TO": "whatsapp:+852",
    "EXCHANGE_RATE_API_KEY": "key", "FALLBACK_USD_HKD_RATE": "7.85",
    "IMPORT_SENDER": "hk.djimport@brinks.com", "EXPORT_SUBJECT_KEYWORD": "USA export",
    "POLL_INTERVAL_MINUTES": "15",
})
def test_poll_gmail_labels_export_email_failed_on_missing_attachment():
    with patch("main.GmailMonitor") as MockMonitor, \
         patch("main.notifier.send_error") as mock_err, \
         patch("main.utils.log_csv"), \
         patch("main.utils.fetch_usd_to_hkd_rate", return_value=7.77):

        mock_monitor = MagicMock()
        MockMonitor.return_value = mock_monitor
        export_email = TriggerEmail(
            id="msg3", email_type="EXPORT",
            body="", attachments=["only_one.pdf"],
            sender="exports@brinks.com", subject="USA export June",
        )
        mock_monitor.get_trigger_emails.return_value = [export_email]

        from main import poll_gmail
        poll_gmail()

        mock_monitor.label_failed.assert_called_once_with("msg3")
        mock_err.assert_called_once()
