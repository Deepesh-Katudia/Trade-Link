import csv
import pytest
from pathlib import Path

from modules.utils import format_mawb, convert_date, log_csv, hkt_now


def test_format_mawb_inserts_dash_after_3_digits():
    assert format_mawb("16011237763") == "160-11237763"


def test_format_mawb_with_different_prefix():
    assert format_mawb("72488029675") == "724-88029675"


def test_format_mawb_strips_existing_dash_and_reformats():
    assert format_mawb("160-11237763") == "160-11237763"


def test_format_mawb_strips_whitespace():
    assert format_mawb(" 16011237763 ") == "160-11237763"


def test_convert_date_dd_mm_yyyy_to_iso():
    assert convert_date("19/06/2026") == "2026-06-19"


def test_convert_date_single_digit_day_month():
    assert convert_date("01/01/2026") == "2026-01-01"


def test_log_csv_creates_file_with_header(tmp_path):
    log_file = tmp_path / "submissions.csv"
    log_csv(log_file, {
        "timestamp": "2026-06-19 14:32:05", "type": "IMPORT", "status": "SUCCESS",
        "ref_number": "ZI/IMP/13/26-27", "mawb": "160-11237763",
        "hawb": "99014671116", "value_usd": "54058.45",
        "udr": "TL001", "error_message": "",
    })
    assert log_file.exists()
    with open(log_file) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["type"] == "IMPORT"
    assert rows[0]["status"] == "SUCCESS"
    assert rows[0]["ref_number"] == "ZI/IMP/13/26-27"


def test_log_csv_appends_without_duplicate_header(tmp_path):
    log_file = tmp_path / "submissions.csv"
    log_csv(log_file, {"type": "IMPORT", "status": "SUCCESS"})
    log_csv(log_file, {"type": "EXPORT", "status": "ERROR"})
    with open(log_file) as f:
        content = f.read()
    assert content.count("timestamp") == 1
    with open(log_file) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2


def test_hkt_now_returns_string():
    result = hkt_now()
    assert isinstance(result, str)
    assert len(result) == 19  # "YYYY-MM-DD HH:MM:SS"
