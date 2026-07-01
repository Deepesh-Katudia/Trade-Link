import pytest
from unittest.mock import MagicMock, patch
from modules.tradelink_bot import (
    _increment_ref, _click_save_draft, _wait_for_confirmation,
    process_import, process_export, TradeLinkError,
    FORBIDDEN_BUTTON_TEXTS,
)
from modules.models import ImportData, ExportData


def test_increment_ref_increments_trailing_number():
    assert _increment_ref("ZI/IMP/12/26-27") == "ZI/IMP/13/26-27"


def test_increment_ref_handles_multi_digit():
    assert _increment_ref("ZI/IMP/99/26-27") == "ZI/IMP/100/26-27"


def test_increment_ref_handles_single_digit():
    assert _increment_ref("ZI/IMP/1/26-27") == "ZI/IMP/2/26-27"


def test_increment_ref_raises_on_unrecognised_format():
    with pytest.raises(TradeLinkError):
        _increment_ref("INVALID")


@pytest.mark.parametrize("forbidden_text", FORBIDDEN_BUTTON_TEXTS)
def test_click_save_draft_raises_if_forbidden_button_is_enabled(forbidden_text):
    page = MagicMock()
    bad_btn = MagicMock()
    bad_btn.count.return_value = 1
    bad_btn.is_enabled.return_value = True
    absent_btn = MagicMock()
    absent_btn.count.return_value = 0

    def get_by_text_side_effect(text, **kwargs):
        if text == forbidden_text:
            return bad_btn
        return absent_btn

    page.get_by_text.side_effect = get_by_text_side_effect

    with pytest.raises(TradeLinkError) as exc:
        _click_save_draft(page)
    assert "SAFETY ABORT" in str(exc.value)
    assert forbidden_text in str(exc.value)


def test_click_save_draft_proceeds_when_forbidden_buttons_absent():
    page = MagicMock()
    absent_btn = MagicMock()
    absent_btn.count.return_value = 0
    page.get_by_text.return_value = absent_btn

    _click_save_draft(page)

    save_calls = [c for c in page.get_by_text.call_args_list
                  if c[0][0] == "Save to Draft"]
    assert len(save_calls) == 1


def test_click_save_draft_proceeds_when_forbidden_button_disabled():
    page = MagicMock()
    disabled_btn = MagicMock()
    disabled_btn.count.return_value = 1
    disabled_btn.is_enabled.return_value = False
    save_btn = MagicMock()
    save_btn.count.return_value = 0

    def get_by_text_side_effect(text, **kwargs):
        if text in FORBIDDEN_BUTTON_TEXTS:
            return disabled_btn
        return save_btn

    page.get_by_text.side_effect = get_by_text_side_effect
    _click_save_draft(page)  # should not raise


def test_forbidden_button_texts_covers_all_variants():
    assert "Sign & Send" in FORBIDDEN_BUTTON_TEXTS
    assert "Submit" in FORBIDDEN_BUTTON_TEXTS
    assert "Sign and Send" in FORBIDDEN_BUTTON_TEXTS


def test_wait_for_confirmation_extracts_udr_ignoring_trailing_params():
    page = MagicMock()
    page.url = "https://cloud.tradelinksig.com/scm-tdec-app/cloneform.do?udr=99887&ts=1700000000"

    new_udr = _wait_for_confirmation(page)

    assert new_udr == "99887"


def test_wait_for_confirmation_falls_back_to_saved_when_udr_absent():
    page = MagicMock()
    page.url = "https://cloud.tradelinksig.com/scm-tdec-app/cloneform.do?ts=1700000000"

    assert _wait_for_confirmation(page) == "SAVED"


def _make_import_data():
    return ImportData(
        flight_number="CX256",
        arrival_date="2026-07-01",
        mawb="160-11237763",
        hawb="HAWB123",
        packages=5,
        quantity_grm=12000,
        cif_value_hkd=1000.50,
        ref_number="",
    )


def _make_export_data():
    return ExportData(
        mawb="724-88029675",
        hawb="HAWB456",
        flight_number="CX257",
        departure_date="2026-07-02",
        fob_value_hkd=2000.75,
        packages="15 PK",
        customer_ref="DW-INV013",
        quantity_ctm=15.5,
    )


def _make_mock_page_for_happy_path(confirmation_url, ref_cell_text="ZI/IMP/12/26-27"):
    """Builds a MagicMock page that drives process_import/process_export
    down the happy path: login succeeds, one previous declaration row is
    found, no forbidden buttons are present, and the confirmation URL
    carries the new udr."""
    page = MagicMock()

    row = MagicMock()
    row.get_attribute.return_value = "555"
    ref_cell = MagicMock()
    ref_cell.inner_text.return_value = ref_cell_text
    row.query_selector.return_value = ref_cell
    page.query_selector_all.return_value = [row]

    absent_btn = MagicMock()
    absent_btn.count.return_value = 0
    page.get_by_text.return_value = absent_btn

    page.url = confirmation_url
    return page


def _make_mock_playwright(mock_page):
    mock_browser = MagicMock()
    mock_browser.new_page.return_value = mock_page
    mock_p = MagicMock()
    mock_p.chromium.launch.return_value = mock_browser
    return mock_p, mock_browser


@patch("modules.tradelink_bot.sync_playwright")
def test_process_import_happy_path_returns_new_udr_and_ref(mock_sync_playwright):
    confirmation_url = "https://cloud.tradelinksig.com/scm-tdec-app/cloneform.do?udr=99887&ts=1700000000"
    mock_page = _make_mock_page_for_happy_path(confirmation_url)
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    new_udr, new_ref = process_import("user", "pass", _make_import_data())

    assert new_udr == "99887"
    assert new_ref == "ZI/IMP/13/26-27"
    save_calls = [c for c in mock_page.get_by_text.call_args_list
                  if c[0][0] == "Save to Draft"]
    assert len(save_calls) == 1
    mock_browser.close.assert_called_once()


@patch("modules.tradelink_bot.sync_playwright")
def test_process_import_raises_tradelink_error_on_login_failure(mock_sync_playwright):
    mock_page = MagicMock()
    mock_page.wait_for_url.side_effect = Exception("timeout")
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    with pytest.raises(TradeLinkError):
        process_import("user", "pass", _make_import_data())

    mock_browser.close.assert_called_once()


@patch("modules.tradelink_bot.sync_playwright")
def test_process_import_raises_tradelink_error_when_no_previous_declaration(mock_sync_playwright):
    mock_page = MagicMock()
    mock_page.query_selector_all.return_value = []
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    with pytest.raises(TradeLinkError):
        process_import("user", "pass", _make_import_data())

    mock_browser.close.assert_called_once()


@patch("modules.tradelink_bot.sync_playwright")
def test_process_import_closes_browser_on_selector_mismatch(mock_sync_playwright):
    mock_page = MagicMock()
    row = MagicMock()
    row.get_attribute.return_value = None  # simulates selector mismatch — UDR unreadable
    mock_page.query_selector_all.return_value = [row]
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    with pytest.raises(TradeLinkError):
        process_import("user", "pass", _make_import_data())

    mock_browser.close.assert_called_once()


@patch("modules.tradelink_bot.sync_playwright")
def test_process_export_happy_path_returns_new_udr(mock_sync_playwright):
    confirmation_url = "https://cloud.tradelinksig.com/scm-tdec-app/cloneform.do?udr=54321"
    mock_page = _make_mock_page_for_happy_path(confirmation_url)
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    new_udr = process_export("user", "pass", _make_export_data())

    assert new_udr == "54321"
    mock_browser.close.assert_called_once()


@patch("modules.tradelink_bot.sync_playwright")
def test_process_export_raises_tradelink_error_when_no_previous_declaration(mock_sync_playwright):
    mock_page = MagicMock()
    mock_page.query_selector_all.return_value = []
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    with pytest.raises(TradeLinkError):
        process_export("user", "pass", _make_export_data())

    mock_browser.close.assert_called_once()
