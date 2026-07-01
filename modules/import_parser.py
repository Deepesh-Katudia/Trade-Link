import re
from modules.models import ImportData, ParseError
from modules.utils import format_mawb, convert_date

# All patterns as module-level constants — update here when real email samples arrive
PATTERN_FLIGHT =       r"Arriving On Flight:\s*([A-Z]{2,3}\s*\d+)"
PATTERN_ARRIVAL_DATE = r"Arrival Date:\s*(\d{2}/\d{2}/\d{4})"
PATTERN_MAWB =         r"MAWB:\s*(\d+)"
PATTERN_HAWB =         r"HAWB:\s*(\d+)"
PATTERN_PACKAGES =     r"Packs:\s*(\d+)"
PATTERN_WEIGHT_KG =    r"(\d+\.\d+)\s*KG\b"
PATTERN_USD_VALUE =    r"USD\s*([\d,]+\.?\d*)"


def _extract(body: str, pattern: str, field_name: str) -> str:
    m = re.search(pattern, body, re.IGNORECASE)
    if not m:
        raise ParseError(field_name)
    return m.group(1).strip()


def parse(email_body: str, usd_to_hkd: float) -> ImportData:
    flight_raw =     _extract(email_body, PATTERN_FLIGHT,       "flight_number")
    arrival_raw =    _extract(email_body, PATTERN_ARRIVAL_DATE, "arrival_date")
    mawb_raw =       _extract(email_body, PATTERN_MAWB,         "mawb")
    hawb =           _extract(email_body, PATTERN_HAWB,         "hawb")
    packages_raw =   _extract(email_body, PATTERN_PACKAGES,     "packages")
    weight_kg_raw =  _extract(email_body, PATTERN_WEIGHT_KG,    "weight_kg")
    usd_value_raw =  _extract(email_body, PATTERN_USD_VALUE,    "usd_value")

    return ImportData(
        flight_number=flight_raw.replace(" ", ""),
        arrival_date=convert_date(arrival_raw),
        mawb=format_mawb(mawb_raw),
        hawb=hawb,
        packages=int(packages_raw),
        quantity_grm=int(round(float(weight_kg_raw) * 1000)),
        cif_value_hkd=round(float(usd_value_raw.replace(",", "")) * usd_to_hkd, 2),
        ref_number="",  # populated by tradelink_bot.process_import()
    )
