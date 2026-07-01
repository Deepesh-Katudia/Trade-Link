import csv
import requests
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_HKT = ZoneInfo("Asia/Hong_Kong")
_EXCHANGE_API_URL = "https://v6.exchangerate-api.com/v6/{key}/pair/USD/HKD"
_CSV_FIELDNAMES = [
    "timestamp", "type", "status", "ref_number",
    "mawb", "hawb", "value_hkd", "udr", "error_message",
]


def hkt_now() -> str:
    return datetime.now(_HKT).strftime("%Y-%m-%d %H:%M:%S")


def fetch_usd_to_hkd_rate(api_key: str, fallback_rate: float) -> float:
    try:
        resp = requests.get(_EXCHANGE_API_URL.format(key=api_key), timeout=10)
        resp.raise_for_status()
        return float(resp.json()["conversion_rate"])
    except Exception:
        return fallback_rate


def format_mawb(raw: str) -> str:
    """Insert dash after first 3 digits: '16011237763' → '160-11237763'"""
    cleaned = raw.strip().replace("-", "").replace(" ", "")
    return f"{cleaned[:3]}-{cleaned[3:]}"


def convert_date(dd_mm_yyyy: str) -> str:
    """Convert '19/06/2026' to '2026-06-19'"""
    return datetime.strptime(dd_mm_yyyy.strip(), "%d/%m/%Y").strftime("%Y-%m-%d")


def log_csv(log_path: Path, row: dict) -> None:
    write_header = not log_path.exists()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=_CSV_FIELDNAMES)
        if write_header:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in _CSV_FIELDNAMES})
