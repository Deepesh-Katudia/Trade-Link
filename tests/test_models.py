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
