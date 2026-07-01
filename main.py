import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from apscheduler.schedulers.blocking import BlockingScheduler

from modules.gmail_monitor import GmailMonitor
from modules import import_parser, export_parser, tradelink_bot, notifier, utils

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

(BASE_DIR / "logs").mkdir(exist_ok=True)
LOG_PATH = BASE_DIR / "logs" / "submissions.csv"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)


def _env(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise RuntimeError(f"Missing required .env variable: {key}")
    return val


def _safe_call(description: str, email_id: str, func, *args, **kwargs) -> None:
    """Run a best-effort side-effect call, swallowing any exception so the
    per-email cleanup/notification path can never crash the poll cycle."""
    try:
        func(*args, **kwargs)
    except Exception as exc:
        log.error(f"Failed to {description} for email {email_id}: {exc}")


def poll_gmail() -> None:
    log.info("Polling Gmail for trigger emails...")
    monitor = GmailMonitor(
        credentials_path=_env("GMAIL_CREDENTIALS_PATH"),
        token_path=_env("GMAIL_TOKEN_PATH"),
        import_sender=_env("IMPORT_SENDER"),
        export_subject_keyword=_env("EXPORT_SUBJECT_KEYWORD"),
    )
    emails = monitor.get_trigger_emails()
    if not emails:
        log.info("No trigger emails found")
        return

    log.info(f"Found {len(emails)} trigger email(s)")
    usd_to_hkd = utils.fetch_usd_to_hkd_rate(
        api_key=_env("EXCHANGE_RATE_API_KEY"),
        fallback_rate=float(_env("FALLBACK_USD_HKD_RATE")),
    )

    username = _env("TRADELINK_USERNAME")
    password = _env("TRADELINK_PASSWORD")
    twilio_cfg = {
        "account_sid": _env("TWILIO_ACCOUNT_SID"),
        "auth_token":  _env("TWILIO_AUTH_TOKEN"),
        "from_":       _env("TWILIO_WHATSAPP_FROM"),
        "to":          _env("TWILIO_WHATSAPP_TO"),
    }

    for email in emails:
        success = False
        ref = mawb = hawb = udr = ""
        value_hkd = 0.0
        error_msg = ""

        try:
            if email.email_type == "IMPORT":
                data = import_parser.parse(email.body, usd_to_hkd=usd_to_hkd)
                udr, ref = tradelink_bot.process_import(username, password, data)
                mawb, hawb, value_hkd = data.mawb, data.hawb, data.cif_value_hkd
                notifier.send_success(
                    **twilio_cfg, form_type="IMPORT", ref=ref,
                    mawb=mawb, hawb=hawb, value_hkd=value_hkd,
                )
                success = True

            elif email.email_type == "EXPORT":
                if len(email.attachments) < 2:
                    raise ValueError(
                        f"Expected 2 PDF attachments, got {len(email.attachments)}"
                    )
                awb_pdf = next(
                    (p for p in email.attachments if Path(p).name.startswith("awb_")),
                    email.attachments[0],
                )
                inv_pdf = next(
                    (p for p in email.attachments if Path(p).name.startswith("invoice_")),
                    email.attachments[1],
                )
                data = export_parser.parse(awb_pdf, inv_pdf, usd_to_hkd=usd_to_hkd)
                udr = tradelink_bot.process_export(username, password, data)
                ref, mawb, hawb, value_hkd = (
                    data.customer_ref, data.mawb, data.hawb, data.fob_value_hkd
                )
                notifier.send_success(
                    **twilio_cfg, form_type="EXPORT", ref=ref,
                    mawb=mawb, hawb=hawb, value_hkd=value_hkd,
                )
                success = True

        except Exception as exc:
            error_msg = str(exc)
            log.error(f"Failed {email.email_type} email {email.id}: {exc}")
            _safe_call(
                "send error notification", email.id, notifier.send_error,
                **twilio_cfg, email_type=email.email_type,
                reason=error_msg, sender=email.sender,
            )

        finally:
            if success:
                _safe_call("label email processed", email.id, monitor.label_processed, email.id)
            else:
                _safe_call("label email failed", email.id, monitor.label_failed, email.id)
            _safe_call("log CSV row", email.id, lambda: utils.log_csv(LOG_PATH, {
                "timestamp":     utils.hkt_now(),
                "type":          email.email_type,
                "status":        "SUCCESS" if success else "ERROR",
                "ref_number":    ref,
                "mawb":          mawb,
                "hawb":          hawb,
                "value_hkd":     str(value_hkd),
                "udr":           udr,
                "error_message": error_msg,
            }))
            for path in email.attachments:
                _safe_call("delete attachment", email.id, Path(path).unlink, missing_ok=True)


if __name__ == "__main__":
    log.info("Starting Tradelink Declarations Auto")
    interval = int(os.getenv("POLL_INTERVAL_MINUTES", "15"))
    scheduler = BlockingScheduler(timezone="Asia/Hong_Kong")
    scheduler.add_job(poll_gmail, "interval", minutes=interval)
    log.info(f"Scheduler running — polling every {interval} minutes. Press Ctrl+C to stop.")
    scheduler.start()
