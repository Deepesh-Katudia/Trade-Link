import re
import pdfplumber
from modules.models import ExportData, ParseError
from modules.utils import format_mawb, convert_date

# AWB PDF patterns — update when real Brink's AWB PDFs are received
AWB_PATTERN_MAWB =     r"(\d{3})\s+[A-Z]{3}\s+(\d{7,})"
AWB_PATTERN_HAWB =     r"HAWB[:\s]+(\d+)"
AWB_PATTERN_ROUTING =  r"([A-Z]{2}\d+)\s+(\d{2}/\d{2}/\d{4})"
AWB_PATTERN_VALUE =    r"Declared Value.*?USD\s*([\d,]+\.?\d*)"
AWB_PATTERN_PACKAGES = r"(\d+)\s*PK"

# Invoice PDF patterns — update when real Dwelica Invoice PDFs are received
INV_PATTERN_REF =    r"(DW-INV\d+)"
INV_PATTERN_WEIGHT = r"(\d+\.?\d*)\s*Ct"


def _extract_text(pdf_path: str) -> str:
    with pdfplumber.open(pdf_path) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _extract(text: str, pattern: str, field_name: str, flags: int = re.IGNORECASE | re.DOTALL) -> str:
    m = re.search(pattern, text, flags)
    if not m:
        raise ParseError(field_name)
    return m.group(1).strip()


def parse(awb_pdf_path: str, invoice_pdf_path: str, usd_to_hkd: float) -> ExportData:
    awb_text = _extract_text(awb_pdf_path)
    inv_text = _extract_text(invoice_pdf_path)

    # MAWB needs two capture groups — handle separately
    mawb_m = re.search(AWB_PATTERN_MAWB, awb_text, re.IGNORECASE)
    if not mawb_m:
        raise ParseError("mawb")
    mawb = f"{mawb_m.group(1)}-{mawb_m.group(2)}"

    hawb = _extract(awb_text, AWB_PATTERN_HAWB, "hawb")

    # Routing gives both flight and date — handle together
    routing_m = re.search(AWB_PATTERN_ROUTING, awb_text, re.IGNORECASE)
    if not routing_m:
        raise ParseError("flight_and_date")
    flight_number = routing_m.group(1)
    departure_date = convert_date(routing_m.group(2))

    usd_raw = _extract(awb_text, AWB_PATTERN_VALUE, "fob_value_usd")
    fob_value_hkd = round(float(usd_raw.replace(",", "")) * usd_to_hkd, 2)

    pkg_num = _extract(awb_text, AWB_PATTERN_PACKAGES, "packages")
    packages = f"{pkg_num} PK"

    customer_ref = _extract(inv_text, INV_PATTERN_REF, "customer_ref")
    weight_raw = _extract(inv_text, INV_PATTERN_WEIGHT, "quantity_ctm")
    quantity_ctm = float(weight_raw)

    return ExportData(
        mawb=mawb,
        hawb=hawb,
        flight_number=flight_number,
        departure_date=departure_date,
        fob_value_hkd=fob_value_hkd,
        packages=packages,
        customer_ref=customer_ref,
        quantity_ctm=quantity_ctm,
    )
