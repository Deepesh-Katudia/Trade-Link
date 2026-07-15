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
    cif_value_usd: float    # USD from email; Tradelink form converts to HKD
    # NOTE: no ref_number — Ref #1 is entered manually by the owner (spec 2026-07-03)


@dataclass
class ExportData:
    mawb: str               # formatted: "724-88029675"
    hawb: str
    flight_number: str
    departure_date: str     # YYYY-MM-DD
    fob_value_usd: float    # USD from PDF; Tradelink form converts to HKD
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
