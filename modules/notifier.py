from twilio.rest import Client
from modules.utils import hkt_now

_SUCCESS_TEMPLATE = (
    "✅ Tradelink Draft Saved\n"
    "Type: {form_type}\n"
    "Ref: {ref}\n"
    "MAWB: {mawb}\n"
    "HAWB: {hawb}\n"
    "Value (HKD): {value_hkd:,.2f}\n"
    "Time: {timestamp} HKT\n"
    "Please review and submit in Tradelink."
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
    ref: str,
    mawb: str,
    hawb: str,
    value_hkd: float,
    account_sid: str,
    auth_token: str,
    from_: str,
    to: str,
) -> None:
    body = _SUCCESS_TEMPLATE.format(
        form_type=form_type,
        ref=ref,
        mawb=mawb,
        hawb=hawb,
        value_hkd=value_hkd,
        timestamp=hkt_now(),
    )
    _send(body, account_sid, auth_token, from_, to)


def send_error(
    email_type: str,
    reason: str,
    sender: str,
    account_sid: str,
    auth_token: str,
    from_: str,
    to: str,
) -> None:
    body = _ERROR_TEMPLATE.format(
        email_type=email_type,
        reason=reason,
        sender=sender,
        timestamp=hkt_now(),
    )
    _send(body, account_sid, auth_token, from_, to)


def _send(body: str, account_sid: str, auth_token: str, from_: str, to: str) -> None:
    client = Client(account_sid, auth_token)
    client.messages.create(body=body, from_=from_, to=to)
