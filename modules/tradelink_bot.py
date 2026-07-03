from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, Page
from modules.models import ImportData, ExportData


class TradeLinkError(Exception):
    pass


# ── URLs ─────────────────────────────────────────────────────────────────────
LOGIN_URL = "https://app.tradelinksig.com/auth/realms/tradelinkbox/protocol/openid-connect/auth"  # VERIFY
DASHBOARD_URL = "https://cloud.tradelinksig.com/scm-tdec-app/maint.do"
# "Create new declaration" entry points — Tradelink pre-fills the static/company
# fields on a new form from the account profile; the bot fills only the
# shipment-specific fields below.
NEW_IMPORT_FORM_URL = "https://cloud.tradelinksig.com/scm-tdec-app/newform.do?formType=FORM1"  # VERIFY
NEW_EXPORT_FORM_URL = "https://cloud.tradelinksig.com/scm-tdec-app/newform.do?formType=FORM2"  # VERIFY

# ── Login selectors — VERIFY against live form using DevTools ────────────────
SEL_USERNAME =  "#username"       # VERIFY
SEL_PASSWORD =  "#password"       # VERIFY
SEL_LOGIN_BTN = "#kc-login"       # VERIFY

# ── Import Form 1 changing fields — VERIFY against live new form ─────────────
# NOTE: Ref #1 is deliberately absent — the owner fills it manually (spec 2026-07-03).
IMPORT_SELECTORS = {
    "flight_number": "#flightNo",        # VERIFY
    "arrival_date":  "#arrivalDate",     # VERIFY
    "mawb":          "#mawbNo",          # VERIFY
    "hawb":          "#hawbNo",          # VERIFY
    "packages":      "#numPackages",     # VERIFY
    "quantity_grm":  "#quantity",        # VERIFY
    "cif_value_hkd": "#cifValue",        # VERIFY
}

# ── Export Form 2 changing fields — VERIFY against live new form ─────────────
# NOTE: Customer Ref is deliberately absent — the owner fills it manually.
EXPORT_SELECTORS = {
    "mawb":           "#mawbNo",         # VERIFY
    "hawb":           "#hawbNo",         # VERIFY
    "flight_number":  "#flightNo",       # VERIFY
    "departure_date": "#departureDate",  # VERIFY
    "fob_value_hkd":  "#fobValue",       # VERIFY
    "packages":       "#numPackages",    # VERIFY
    "quantity_ctm":   "#quantity",       # VERIFY
}

# ── Safety ───────────────────────────────────────────────────────────────────
FORBIDDEN_BUTTON_TEXTS = ["Sign & Send", "Submit", "Sign and Send"]
SEL_DRAFT_CONFIRM = ".success-message"  # VERIFY — element shown after successful draft save


def _login(page: Page, username: str, password: str) -> None:
    page.goto(LOGIN_URL)
    page.fill(SEL_USERNAME, username)
    page.fill(SEL_PASSWORD, password)
    page.click(SEL_LOGIN_BTN)
    try:
        page.wait_for_url("**/maint.do", timeout=30_000)
    except Exception:
        raise TradeLinkError("Login failed — check credentials or Tradelink availability")


def _fill_field(page: Page, selector: str, value: str) -> None:
    page.fill(selector, "")
    page.fill(selector, value)


def _click_save_draft(page: Page) -> None:
    for text in FORBIDDEN_BUTTON_TEXTS:
        btn = page.get_by_text(text, exact=True)
        if btn.count() > 0 and btn.is_enabled():
            raise TradeLinkError(f"SAFETY ABORT: '{text}' button is present and enabled — refusing to proceed")
    page.get_by_text("Save to Draft", exact=True).click()


def _wait_for_confirmation(page: Page) -> str:
    page.wait_for_selector(SEL_DRAFT_CONFIRM, timeout=15_000)
    url = page.url
    query_params = parse_qs(urlsplit(url).query)
    udr_values = query_params.get("udr")
    return udr_values[0] if udr_values else "SAVED"


def _save_new_form(page: Page, form_url: str, selectors: dict, values: dict) -> str:
    """Open a new blank declaration form, fill the changing fields, save as
    Draft. Tradelink pre-fills all static fields; Ref fields are left for the
    owner. Returns the new declaration's UDR (or "SAVED" if not in the URL)."""
    page.goto(form_url)
    page.wait_for_load_state("networkidle")
    for field_name, value in values.items():
        _fill_field(page, selectors[field_name], value)
    _click_save_draft(page)
    return _wait_for_confirmation(page)


def process_import(username: str, password: str, data: ImportData) -> str:
    """Create a new Import Form 1 draft on Tradelink. Returns the new UDR."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            _login(page, username, password)
            return _save_new_form(page, NEW_IMPORT_FORM_URL, IMPORT_SELECTORS, {
                "flight_number": data.flight_number,
                "arrival_date":  data.arrival_date,
                "mawb":          data.mawb,
                "hawb":          data.hawb,
                "packages":      str(data.packages),
                "quantity_grm":  str(data.quantity_grm),
                "cif_value_hkd": str(data.cif_value_hkd),
            })
        finally:
            browser.close()


def process_export(username: str, password: str, data: ExportData) -> str:
    """Create a new Export Form 2 draft on Tradelink. Returns the new UDR."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            _login(page, username, password)
            return _save_new_form(page, NEW_EXPORT_FORM_URL, EXPORT_SELECTORS, {
                "mawb":           data.mawb,
                "hawb":           data.hawb,
                "flight_number":  data.flight_number,
                "departure_date": data.departure_date,
                "fob_value_hkd":  str(data.fob_value_hkd),
                "packages":       data.packages,
                "quantity_ctm":   str(data.quantity_ctm),
            })
        finally:
            browser.close()
