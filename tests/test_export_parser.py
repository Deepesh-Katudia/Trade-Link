import pytest
from unittest.mock import patch, MagicMock
from modules.export_parser import parse
from modules.models import ParseError

# Text extracted from Brink's AWB PDF — update patterns when real PDFs arrive
SAMPLE_AWB_TEXT = """
724 HKG 88029675
Reference: 34053672696
HAWB: 34053672696
Routing: LX139 20/06/2026 ZRH
Declared Value for Customs USD 10,050.00
15 PK  42.0 KG
"""

# Text extracted from Dwelica Invoice PDF — update when real PDFs arrive
SAMPLE_INV_TEXT = """
Dwelica Limited
Invoice No: DW-INV013
Date: 20/06/2026
Weight: 42.73 Ct
"""


def _make_pdfplumber_mock(awb_text: str, inv_text: str):
    def open_side_effect(path):
        text = awb_text if "awb" in str(path).lower() else inv_text
        page = MagicMock()
        page.extract_text.return_value = text
        ctx = MagicMock()
        ctx.__enter__.return_value.pages = [page]
        return ctx
    return open_side_effect


@pytest.fixture
def parsed():
    with patch("modules.export_parser.pdfplumber.open",
               side_effect=_make_pdfplumber_mock(SAMPLE_AWB_TEXT, SAMPLE_INV_TEXT)):
        return parse("awb_doc.pdf", "invoice_doc.pdf", usd_to_hkd=7.77)


def test_parse_extracts_mawb_with_dash(parsed):
    assert parsed.mawb == "724-88029675"


def test_parse_extracts_hawb(parsed):
    assert parsed.hawb == "34053672696"


def test_parse_extracts_flight_number(parsed):
    assert parsed.flight_number == "LX139"


def test_parse_converts_departure_date_to_iso(parsed):
    assert parsed.departure_date == "2026-06-20"


def test_parse_converts_fob_value_to_hkd(parsed):
    assert parsed.fob_value_hkd == round(10050.00 * 7.77, 2)


def test_parse_extracts_packages_with_pk_suffix(parsed):
    assert parsed.packages == "15 PK"


def test_parse_extracts_customer_ref_from_invoice(parsed):
    assert parsed.customer_ref == "DW-INV013"


def test_parse_extracts_quantity_ctm_from_invoice(parsed):
    assert parsed.quantity_ctm == 42.73


def test_parse_raises_on_missing_mawb():
    broken_awb = SAMPLE_AWB_TEXT.replace("724 HKG 88029675", "")
    with patch("modules.export_parser.pdfplumber.open",
               side_effect=_make_pdfplumber_mock(broken_awb, SAMPLE_INV_TEXT)):
        with pytest.raises(ParseError) as exc:
            parse("awb.pdf", "invoice.pdf", usd_to_hkd=7.77)
    assert exc.value.field_name == "mawb"


def test_parse_raises_on_missing_customer_ref():
    broken_inv = SAMPLE_INV_TEXT.replace("DW-INV013", "")
    with patch("modules.export_parser.pdfplumber.open",
               side_effect=_make_pdfplumber_mock(SAMPLE_AWB_TEXT, broken_inv)):
        with pytest.raises(ParseError) as exc:
            parse("awb.pdf", "invoice.pdf", usd_to_hkd=7.77)
    assert exc.value.field_name == "customer_ref"


def test_parse_raises_on_missing_quantity_ctm():
    broken_inv = SAMPLE_INV_TEXT.replace("42.73 Ct", "")
    with patch("modules.export_parser.pdfplumber.open",
               side_effect=_make_pdfplumber_mock(SAMPLE_AWB_TEXT, broken_inv)):
        with pytest.raises(ParseError) as exc:
            parse("awb.pdf", "invoice.pdf", usd_to_hkd=7.77)
    assert exc.value.field_name == "quantity_ctm"
