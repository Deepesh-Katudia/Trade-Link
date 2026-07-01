import pytest
from modules.import_parser import parse
from modules.models import ParseError

# Exact format from the FRD sample email — verify against real samples when received
SAMPLE_EMAIL = """From: ZEEL IMPEX, SURAT, IN
To: Dwelica Limited, Tsim Sha Tsui, HK
Goods: LAB GROWN CUT & POLISHED 4.33 KG 0.015
0.00 KGS  USD 6955.00
Packs: 1  MAWB: 16011237763  HAWB: 99014671116
Arriving On Flight: CX 660  Arrival Date: 19/06/2026
(*) Estimated Delivery Date: 20/06/2026"""


def test_parse_removes_space_from_flight_number():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.flight_number == "CX660"


def test_parse_converts_arrival_date_to_iso():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.arrival_date == "2026-06-19"


def test_parse_formats_mawb_with_dash():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.mawb == "160-11237763"


def test_parse_extracts_hawb_as_is():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.hawb == "99014671116"


def test_parse_extracts_packages_as_int():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.packages == 1


def test_parse_converts_kg_to_grams():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.quantity_grm == 4330


def test_parse_rounds_kg_to_grams_instead_of_truncating():
    # 4.3305 KG * 1000 = 4330.4999999999995 due to float imprecision —
    # truncation (int()) would wrongly give 4330; rounding gives the correct 4330.
    # Use a value where truncation vs rounding clearly diverge: 1.0009 KG -> 1000.9 -> round to 1001.
    email = SAMPLE_EMAIL.replace("4.33 KG", "1.0009 KG")
    result = parse(email, usd_to_hkd=7.77)
    assert result.quantity_grm == 1001


def test_parse_converts_usd_to_hkd():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.cif_value_hkd == round(6955.00 * 7.77, 2)


def test_parse_sets_ref_number_to_empty_string():
    result = parse(SAMPLE_EMAIL, usd_to_hkd=7.77)
    assert result.ref_number == ""


def test_parse_raises_parse_error_for_missing_mawb():
    broken = SAMPLE_EMAIL.replace("MAWB: 16011237763", "")
    with pytest.raises(ParseError) as exc:
        parse(broken, usd_to_hkd=7.77)
    assert exc.value.field_name == "mawb"


def test_parse_raises_parse_error_for_missing_weight():
    broken = SAMPLE_EMAIL.replace("4.33 KG", "")
    with pytest.raises(ParseError) as exc:
        parse(broken, usd_to_hkd=7.77)
    assert exc.value.field_name == "weight_kg"


def test_parse_raises_parse_error_for_missing_usd_value():
    broken = SAMPLE_EMAIL.replace("USD 6955.00", "")
    with pytest.raises(ParseError) as exc:
        parse(broken, usd_to_hkd=7.77)
    assert exc.value.field_name == "usd_value"


def test_parse_handles_comma_in_usd_value():
    email = SAMPLE_EMAIL.replace("USD 6955.00", "USD 16,955.00")
    result = parse(email, usd_to_hkd=7.77)
    assert result.cif_value_hkd == round(16955.00 * 7.77, 2)
