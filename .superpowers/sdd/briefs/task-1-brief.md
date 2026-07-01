# Task 1: Project Scaffold + Data Models

## Context
This is Task 1 of 9 for the Tradelink Declarations Auto project — a Python background script that monitors Gmail, parses emails/PDFs, fills Tradelink trade declaration forms via Playwright, and saves as Draft only (never submits). You are building the project foundation: directory structure, config files, and the shared data models all other modules depend on.

## Global Constraints
- Python 3.10+ (uses `zoneinfo` from stdlib)
- Script MUST NEVER click "Sign & Send" — only "Save to Draft"
- All credentials in `.env` — never hardcoded
- Playwright runs headless=True at all times
- Target platform: Windows 10/11, Python 3.10+

## Your Job
Create the complete project scaffold and the `modules/models.py` file containing all shared data types.

## Files to Create

### Directory structure
```
tradelink-declarations-auto/
├── requirements.txt
├── .env.example
├── pytest.ini
├── modules/
│   └── __init__.py          (empty)
├── tests/
│   └── __init__.py          (empty)
└── logs/
    └── .gitkeep             (empty)
```

### `requirements.txt`
```
playwright==1.44.*
google-api-python-client==2.*
google-auth-httplib2
google-auth-oauthlib
pdfplumber==0.11.*
twilio==9.*
APScheduler==3.*
python-dotenv==1.*
requests==2.*
pytest==8.*
pytest-mock==3.*
```

### `pytest.ini`
```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
```

### `.env.example`
```
TRADELINK_USERNAME=
TRADELINK_PASSWORD=
GMAIL_CREDENTIALS_PATH=./gmail_oauth_creds.json
GMAIL_TOKEN_PATH=./gmail_token.json
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
TWILIO_WHATSAPP_TO=whatsapp:+852XXXXXXXX
EXCHANGE_RATE_API_KEY=
POLL_INTERVAL_MINUTES=15
IMPORT_SENDER=hk.djimport@brinks.com
EXPORT_SUBJECT_KEYWORD=USA export
FALLBACK_USD_HKD_RATE=7.85
```

### `modules/models.py`
```python
from dataclasses import dataclass, field


class ParseError(Exception):
    def __init__(self, field_name: str, context: str = ""):
        self.field_name = field_name
        msg = f"Failed to extract field '{field_name}'"
        if context:
            msg += f": {context}"
        super().__init__(msg)


@dataclass
class ImportData:
    flight_number: str
    arrival_date: str       # YYYY-MM-DD
    mawb: str               # formatted: "160-11237763"
    hawb: str
    packages: int
    quantity_grm: int       # KG × 1000, integer grams
    cif_value_hkd: float    # USD × live rate, rounded 2dp
    ref_number: str         # "ZI/IMP/13/26-27" — set by tradelink_bot


@dataclass
class ExportData:
    mawb: str               # formatted: "724-88029675"
    hawb: str
    flight_number: str
    departure_date: str     # YYYY-MM-DD
    fob_value_hkd: float    # USD × live rate, rounded 2dp
    packages: str           # "15 PK"
    customer_ref: str       # "DW-INV013"
    quantity_ctm: float


@dataclass
class TriggerEmail:
    id: str
    email_type: str         # "IMPORT" or "EXPORT"
    body: str
    attachments: list       # list[str] — temp file paths (Export only)
    sender: str
    subject: str
```

### `tests/test_models.py`
```python
import pytest
from dataclasses import fields
from modules.models import ImportData, ExportData, TriggerEmail, ParseError


def test_import_data_has_required_fields():
    field_names = {f.name for f in fields(ImportData)}
    assert field_names == {
        "flight_number", "arrival_date", "mawb", "hawb",
        "packages", "quantity_grm", "cif_value_hkd", "ref_number"
    }


def test_export_data_has_required_fields():
    field_names = {f.name for f in fields(ExportData)}
    assert field_names == {
        "mawb", "hawb", "flight_number", "departure_date",
        "fob_value_hkd", "packages", "customer_ref", "quantity_ctm"
    }


def test_trigger_email_has_required_fields():
    field_names = {f.name for f in fields(TriggerEmail)}
    assert field_names == {"id", "email_type", "body", "attachments", "sender", "subject"}


def test_parse_error_carries_field_name():
    err = ParseError("weight_kg")
    assert err.field_name == "weight_kg"
    assert "weight_kg" in str(err)


def test_import_data_is_constructible():
    d = ImportData(
        flight_number="CX660", arrival_date="2026-06-19",
        mawb="160-11237763", hawb="99014671116",
        packages=1, quantity_grm=4330, cif_value_hkd=54058.45,
        ref_number="ZI/IMP/13/26-27",
    )
    assert d.flight_number == "CX660"


def test_export_data_is_constructible():
    d = ExportData(
        mawb="724-88029675", hawb="34053672696",
        flight_number="LX139", departure_date="2026-06-20",
        fob_value_hkd=78234.00, packages="15 PK",
        customer_ref="DW-INV013", quantity_ctm=42.73,
    )
    assert d.customer_ref == "DW-INV013"
```

## Steps
1. Create all files and directories exactly as specified above
2. Run `pip install -r requirements.txt` to install dependencies
3. Run `pytest tests/test_models.py -v` — must show 6 PASS
4. Run `git add .` and `git commit -m "feat: scaffold project and add data models"`

## Report File
Write your full report to: `E:\Claude\Tradelink\tradelink-declarations-auto\.superpowers\sdd\briefs\task-1-report.md`

Report must include:
- STATUS: DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED
- Commits made (short hash)
- Test results (exact output)
- Any concerns
