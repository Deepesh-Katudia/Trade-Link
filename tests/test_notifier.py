import pytest
from unittest.mock import patch, MagicMock
import requests
from modules.notifier import send_success, send_error, WASENDER_API_URL


@pytest.fixture
def post_mock():
    with patch("modules.notifier.requests.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        yield mock_post


def test_send_success_posts_to_wasender_with_bearer_auth(post_mock):
    send_success(
        form_type="IMPORT",
        mawb="160-11237763",
        hawb="99014671116",
        value_usd=54058.45,
        api_key="wsk_test_key",
        to="+85212345678",
    )
    post_mock.assert_called_once()
    args, kwargs = post_mock.call_args
    assert args[0] == WASENDER_API_URL
    assert kwargs["headers"]["Authorization"] == "Bearer wsk_test_key"
    assert kwargs["json"]["to"] == "+85212345678"


def test_send_success_body_contains_required_fields(post_mock):
    send_success(
        form_type="EXPORT",
        mawb="724-88029675",
        hawb="34053672696",
        value_usd=78234.00,
        api_key="wsk_test_key",
        to="+85212345678",
    )
    text = post_mock.call_args.kwargs["json"]["text"]
    assert "EXPORT" in text
    assert "724-88029675" in text
    assert "34053672696" in text
    assert "78,234.00" in text
    assert "Ref" in text  # reminder to fill the Ref number manually
    assert "review" in text.lower()


def test_send_error_posts_to_wasender(post_mock):
    send_error(
        email_type="IMPORT",
        reason="Failed to extract field 'mawb'",
        sender="hk.djimport@brinks.com",
        api_key="wsk_test_key",
        to="+85212345678",
    )
    post_mock.assert_called_once()
    text = post_mock.call_args.kwargs["json"]["text"]
    assert "IMPORT" in text
    assert "Failed to extract field 'mawb'" in text
    assert "hk.djimport@brinks.com" in text
    assert "Action required" in text


def test_send_success_includes_hkt_timestamp(post_mock):
    with patch("modules.notifier.hkt_now", return_value="2026-07-03 14:32:05"):
        send_success(
            form_type="IMPORT", mawb="160-11237763",
            hawb="99014671116", value_usd=100.0,
            api_key="k", to="+1",
        )
    text = post_mock.call_args.kwargs["json"]["text"]
    assert "2026-07-03 14:32:05" in text
    assert "HKT" in text


def test_send_error_includes_hkt_timestamp(post_mock):
    with patch("modules.notifier.hkt_now", return_value="2026-07-03 14:32:05"):
        send_error(
            email_type="IMPORT", reason="test error",
            sender="test@test.com", api_key="k", to="+1",
        )
    text = post_mock.call_args.kwargs["json"]["text"]
    assert "2026-07-03 14:32:05" in text
    assert "HKT" in text


def test_send_raises_on_http_error(post_mock):
    post_mock.return_value.raise_for_status.side_effect = requests.HTTPError("401 Unauthorized")
    with pytest.raises(requests.HTTPError):
        send_error(
            email_type="IMPORT", reason="x", sender="s@s.com",
            api_key="bad_key", to="+1",
        )


def test_send_uses_timeout(post_mock):
    send_error(
        email_type="IMPORT", reason="x", sender="s@s.com",
        api_key="k", to="+1",
    )
    assert post_mock.call_args.kwargs["timeout"] == 30
