import pytest
from unittest.mock import MagicMock, patch, call
from modules.tradelink_bot import (
    _increment_ref, _click_save_draft, TradeLinkError,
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


def test_click_save_draft_raises_if_sign_and_send_is_enabled():
    page = MagicMock()
    bad_btn = MagicMock()
    bad_btn.count.return_value = 1
    bad_btn.is_enabled.return_value = True
    page.get_by_text.return_value = bad_btn

    with pytest.raises(TradeLinkError) as exc:
        _click_save_draft(page)
    assert "SAFETY ABORT" in str(exc.value)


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
