import pytest
from unittest.mock import patch, MagicMock
from modules.notifier import send_success, send_error


@pytest.fixture
def twilio_mock():
    with patch("modules.notifier.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        yield mock_client_cls, mock_client


def test_send_success_calls_twilio_with_correct_params(twilio_mock):
    mock_client_cls, mock_client = twilio_mock
    send_success(
        form_type="IMPORT",
        ref="ZI/IMP/13/26-27",
        mawb="160-11237763",
        hawb="99014671116",
        value_hkd=54058.45,
        account_sid="ACtest",
        auth_token="token123",
        from_="whatsapp:+14155238886",
        to="whatsapp:+85212345678",
    )
    mock_client_cls.assert_called_once_with("ACtest", "token123")
    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["from_"] == "whatsapp:+14155238886"
    assert call_kwargs["to"] == "whatsapp:+85212345678"


def test_send_success_body_contains_required_fields(twilio_mock):
    mock_client_cls, mock_client = twilio_mock
    send_success(
        form_type="EXPORT",
        ref="DW-INV013",
        mawb="724-88029675",
        hawb="34053672696",
        value_hkd=78234.00,
        account_sid="ACtest",
        auth_token="token123",
        from_="whatsapp:+14155238886",
        to="whatsapp:+85212345678",
    )
    body = mock_client.messages.create.call_args.kwargs["body"]
    assert "EXPORT" in body
    assert "DW-INV013" in body
    assert "724-88029675" in body
    assert "34053672696" in body
    assert "78,234.00" in body
    assert "Please review and submit in Tradelink" in body


def test_send_error_calls_twilio(twilio_mock):
    mock_client_cls, mock_client = twilio_mock
    send_error(
        email_type="IMPORT",
        reason="Failed to extract field 'mawb'",
        sender="hk.djimport@brinks.com",
        account_sid="ACtest",
        auth_token="token123",
        from_="whatsapp:+14155238886",
        to="whatsapp:+85212345678",
    )
    mock_client_cls.assert_called_once_with("ACtest", "token123")
    mock_client.messages.create.assert_called_once()


def test_send_error_body_contains_required_fields(twilio_mock):
    mock_client_cls, mock_client = twilio_mock
    send_error(
        email_type="EXPORT",
        reason="ParseError: quantity_ctm",
        sender="sender@example.com",
        account_sid="ACtest",
        auth_token="token123",
        from_="whatsapp:+14155238886",
        to="whatsapp:+85212345678",
    )
    body = mock_client.messages.create.call_args.kwargs["body"]
    assert "EXPORT" in body
    assert "ParseError: quantity_ctm" in body
    assert "sender@example.com" in body
    assert "Action required" in body


def test_send_success_includes_hkt_timestamp(twilio_mock):
    mock_client_cls, mock_client = twilio_mock
    with patch("modules.notifier.hkt_now", return_value="2026-06-19 14:32:05"):
        send_success(
            form_type="IMPORT", ref="ZI/IMP/13/26-27",
            mawb="160-11237763", hawb="99014671116", value_hkd=100.0,
            account_sid="ACtest", auth_token="token",
            from_="whatsapp:+1", to="whatsapp:+2",
        )
    body = mock_client.messages.create.call_args.kwargs["body"]
    assert "2026-06-19 14:32:05" in body
    assert "HKT" in body


def test_send_error_includes_hkt_timestamp(twilio_mock):
    mock_client_cls, mock_client = twilio_mock
    with patch("modules.notifier.hkt_now", return_value="2026-06-19 14:32:05"):
        send_error(
            email_type="IMPORT", reason="test error",
            sender="test@test.com",
            account_sid="ACtest", auth_token="token",
            from_="whatsapp:+1", to="whatsapp:+2",
        )
    body = mock_client.messages.create.call_args.kwargs["body"]
    assert "2026-06-19 14:32:05" in body
    assert "HKT" in body
