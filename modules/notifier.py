import requests
from modules.utils import hkt_now

# WaSender send-message endpoint — VERIFY exact URL and payload field names
# against the client's WaSender subscription dashboard/docs before go-live.
WASENDER_API_URL = "https://www.wasenderapi.com/api/send-message"  # VERIFY

_REQUEST_TIMEOUT_SECONDS = 30

_SUCCESS_TEMPLATE = (
    "✅ Tradelink Draft Saved\n"
    "Type: {form_type}\n"
    "MAWB: {mawb}\n"
    "HAWB: {hawb}\n"
    "Value (HKD): {value_hkd:,.2f}\n"
    "Time: {timestamp} HKT\n"
    "Please review, fill in the Ref number, and submit in Tradelink."
)

_ERROR_TEMPLATE = (
    "❌ Tradelink Automation Error\n"
    "Type: {email_type}\n"
    "Reason: {reason}\n"
    "From: {sender}\n"
    "Time: {timestamp} HKT\n"
    "Action required: Please process this declaration manually."
)


def send_success(
    form_type: str,
    mawb: str,
    hawb: str,
    value_hkd: float,
    api_key: str,
    to: str,
) -> None:
    text = _SUCCESS_TEMPLATE.format(
        form_type=form_type,
        mawb=mawb,
        hawb=hawb,
        value_hkd=value_hkd,
        timestamp=hkt_now(),
    )
    _send(text, api_key, to)


def send_error(
    email_type: str,
    reason: str,
    sender: str,
    api_key: str,
    to: str,
) -> None:
    text = _ERROR_TEMPLATE.format(
        email_type=email_type,
        reason=reason,
        sender=sender,
        timestamp=hkt_now(),
    )
    _send(text, api_key, to)


def _send(text: str, api_key: str, to: str) -> None:
    response = requests.post(
        WASENDER_API_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"to": to, "text": text},
        timeout=_REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
