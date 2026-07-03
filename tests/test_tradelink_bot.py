import pytest
from unittest.mock import MagicMock, patch
from modules.tradelink_bot import (
    _click_save_draft, _wait_for_confirmation,
    process_import, process_export, TradeLinkError,
    FORBIDDEN_BUTTON_TEXTS, IMPORT_SELECTORS, EXPORT_SELECTORS,
    NEW_IMPORT_FORM_URL, NEW_EXPORT_FORM_URL,
)
from modules.models import ImportData, ExportData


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
    page.url = "https://cloud.tradelinksig.com/scm-tdec-app/newform.do?udr=99887&ts=1700000000"

    assert _wait_for_confirmation(page) == "99887"


def test_wait_for_confirmation_falls_back_to_saved_when_udr_absent():
    page = MagicMock()
    page.url = "https://cloud.tradelinksig.com/scm-tdec-app/newform.do?ts=1700000000"

    assert _wait_for_confirmation(page) == "SAVED"


def test_import_selectors_do_not_include_ref_field():
    # Ref #1 is entered manually by the owner — the bot must not touch it.
    assert "ref_number" not in IMPORT_SELECTORS
    assert set(IMPORT_SELECTORS) == {
        "flight_number", "arrival_date", "mawb", "hawb",
        "packages", "quantity_grm", "cif_value_hkd",
    }


def test_export_selectors_do_not_include_customer_ref_field():
    assert "customer_ref" not in EXPORT_SELECTORS
    assert set(EXPORT_SELECTORS) == {
        "mawb", "hawb", "flight_number", "departure_date",
        "fob_value_hkd", "packages", "quantity_ctm",
    }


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


def _make_mock_page_for_happy_path(confirmation_url):
    """Mock page that drives process_import/process_export down the happy
    path: login succeeds, no forbidden buttons present, confirmation URL
    carries the new udr."""
    page = MagicMock()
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
def test_process_import_opens_new_form_and_returns_udr(mock_sync_playwright):
    confirmation_url = "https://cloud.tradelinksig.com/scm-tdec-app/newform.do?udr=99887"
    mock_page = _make_mock_page_for_happy_path(confirmation_url)
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    udr = process_import("user", "pass", _make_import_data())

    assert udr == "99887"
    goto_urls = [c[0][0] for c in mock_page.goto.call_args_list]
    assert NEW_IMPORT_FORM_URL in goto_urls
    save_calls = [c for c in mock_page.get_by_text.call_args_list
                  if c[0][0] == "Save to Draft"]
    assert len(save_calls) == 1
    mock_browser.close.assert_called_once()


@patch("modules.tradelink_bot.sync_playwright")
def test_process_import_fills_all_changing_fields_and_no_ref(mock_sync_playwright):
    confirmation_url = "https://cloud.tradelinksig.com/scm-tdec-app/newform.do?udr=1"
    mock_page = _make_mock_page_for_happy_path(confirmation_url)
    mock_p, _ = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    process_import("user", "pass", _make_import_data())

    filled_selectors = {c[0][0] for c in mock_page.fill.call_args_list}
    # login fields + all 7 import selectors, nothing else
    for selector in IMPORT_SELECTORS.values():
        assert selector in filled_selectors
    filled_values = [c[0][1] for c in mock_page.fill.call_args_list]
    assert "160-11237763" in filled_values
    assert "CX256" in filled_values
    assert "12000" in filled_values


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
def test_process_import_closes_browser_when_save_confirmation_fails(mock_sync_playwright):
    mock_page = _make_mock_page_for_happy_path("https://x/newform.do")
    mock_page.wait_for_selector.side_effect = Exception("timeout waiting for confirmation")
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    with pytest.raises(Exception):
        process_import("user", "pass", _make_import_data())

    mock_browser.close.assert_called_once()


@patch("modules.tradelink_bot.sync_playwright")
def test_process_export_opens_new_form_and_returns_udr(mock_sync_playwright):
    confirmation_url = "https://cloud.tradelinksig.com/scm-tdec-app/newform.do?udr=54321"
    mock_page = _make_mock_page_for_happy_path(confirmation_url)
    mock_p, mock_browser = _make_mock_playwright(mock_page)
    mock_sync_playwright.return_value.__enter__.return_value = mock_p

    udr = process_export("user", "pass", _make_export_data())

    assert udr == "54321"
    goto_urls = [c[0][0] for c in mock_page.goto.call_args_list]
    assert NEW_EXPORT_FORM_URL in goto_urls
    mock_browser.close.assert_called_once()
