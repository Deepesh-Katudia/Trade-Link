import re
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, Page
from modules.models import ImportData, ExportData


class TradeLinkError(Exception):
    pass


# ── URLs ─────────────────────────────────────────────────────────────────────
LOGIN_URL = "https://app.tradelinksig.com/auth/realms/tradelinkbox/protocol/openid-connect/auth"  # VERIFY
DASHBOARD_URL = "https://cloud.tradelinksig.com/scm-tdec-app/maint.do"
CLONE_BASE_URL = "https://cloud.tradelinksig.com/scm-tdec-app/cloneform.do"

# ── Login selectors — VERIFY against live form using DevTools ────────────────
SEL_USERNAME =  "#username"       # VERIFY
SEL_PASSWORD =  "#password"       # VERIFY
SEL_LOGIN_BTN = "#kc-login"       # VERIFY

# ── Dashboard selectors — VERIFY ─────────────────────────────────────────────
SEL_DECL_TABLE_ROWS = "table tbody tr"          # VERIFY — rows in declarations list
SEL_ROW_UDR_ATTR =    "data-udr"                # VERIFY — attribute holding UDR on each row
SEL_ROW_REF_CELL =    "td.ref-number"           # VERIFY — cell with Ref #1 in Import list
SEL_FORM_TYPE_FILTER = "select#formType"         # VERIFY — dropdown to filter by form type
IMPORT_FORM_VALUE =    "FORM1"                   # VERIFY — option value for Import Form 1
EXPORT_FORM_VALUE =    "FORM2"                   # VERIFY — option value for Export Form 2

# ── Import Form 1 field selectors — VERIFY against live cloned form ──────────
IMPORT_SELECTORS = {
    "flight_number": "#flightNo",        # VERIFY
    "arrival_date":  "#arrivalDate",     # VERIFY
    "mawb":          "#mawbNo",          # VERIFY
    "hawb":          "#hawbNo",          # VERIFY
    "packages":      "#numPackages",     # VERIFY
    "quantity_grm":  "#quantity",        # VERIFY
    "cif_value_hkd": "#cifValue",        # VERIFY
    "ref_number":    "#refNo1",          # VERIFY
}

# ── Export Form 2 field selectors — VERIFY against live cloned form ──────────
EXPORT_SELECTORS = {
    "mawb":           "#mawbNo",         # VERIFY
    "hawb":           "#hawbNo",         # VERIFY
    "flight_number":  "#flightNo",       # VERIFY
    "departure_date": "#departureDate",  # VERIFY
    "fob_value_hkd":  "#fobValue",       # VERIFY
    "packages":       "#numPackages",    # VERIFY
    "customer_ref":   "#customerRef1",   # VERIFY
    "quantity_ctm":   "#quantity",       # VERIFY
}

# ── Safety ───────────────────────────────────────────────────────────────────
FORBIDDEN_BUTTON_TEXTS = ["Sign & Send", "Submit", "Sign and Send"]
SEL_DRAFT_CONFIRM = ".success-message"  # VERIFY — element shown after successful draft save

_REF_PATTERN = re.compile(r"^(.*?)(\d+)(/\d{2}-\d{2})$")


def _increment_ref(ref: str) -> str:
    m = _REF_PATTERN.match(ref)
    if not m:
        raise TradeLinkError(f"Cannot parse ref number format: '{ref}'")
    prefix, num, suffix = m.group(1), int(m.group(2)), m.group(3)
    return f"{prefix}{num + 1}{suffix}"


def _login(page: Page, username: str, password: str) -> None:
    page.goto(LOGIN_URL)
    page.fill(SEL_USERNAME, username)
    page.fill(SEL_PASSWORD, password)
    page.click(SEL_LOGIN_BTN)
    try:
        page.wait_for_url("**/maint.do", timeout=30_000)
    except Exception:
        raise TradeLinkError("Login failed — check credentials or Tradelink availability")


def _select_form_type(page: Page, form_value: str) -> None:
    page.goto(DASHBOARD_URL)
    page.select_option(SEL_FORM_TYPE_FILTER, form_value)
    page.wait_for_load_state("networkidle")


def _find_last_udr(page: Page, form_value: str) -> str:
    _select_form_type(page, form_value)
    rows = page.query_selector_all(SEL_DECL_TABLE_ROWS)
    if not rows:
        raise TradeLinkError(f"No previous declaration found to clone (form type: {form_value})")
    udr = rows[0].get_attribute(SEL_ROW_UDR_ATTR)
    if not udr:
        raise TradeLinkError("Could not read UDR from first row — verify SEL_ROW_UDR_ATTR selector")
    return udr


def _read_last_import_ref(page: Page) -> str:
    rows = page.query_selector_all(SEL_DECL_TABLE_ROWS)
    if not rows:
        raise TradeLinkError("No import declarations found — cannot read last ref number")
    cell = rows[0].query_selector(SEL_ROW_REF_CELL)
    if not cell:
        raise TradeLinkError("Could not find ref number cell — verify SEL_ROW_REF_CELL selector")
    return cell.inner_text().strip()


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


def process_import(username: str, password: str, data: ImportData) -> tuple[str, str]:
    """Returns (new_udr, new_ref_number). Reads last ref from Tradelink and increments it."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            _login(page, username, password)
            udr = _find_last_udr(page, IMPORT_FORM_VALUE)
            last_ref = _read_last_import_ref(page)
            new_ref = _increment_ref(last_ref)

            page.goto(f"{CLONE_BASE_URL}?udr={udr}")
            page.wait_for_load_state("networkidle")

            _fill_field(page, IMPORT_SELECTORS["flight_number"], data.flight_number)
            _fill_field(page, IMPORT_SELECTORS["arrival_date"],  data.arrival_date)
            _fill_field(page, IMPORT_SELECTORS["mawb"],          data.mawb)
            _fill_field(page, IMPORT_SELECTORS["hawb"],          data.hawb)
            _fill_field(page, IMPORT_SELECTORS["packages"],      str(data.packages))
            _fill_field(page, IMPORT_SELECTORS["quantity_grm"],  str(data.quantity_grm))
            _fill_field(page, IMPORT_SELECTORS["cif_value_hkd"], str(data.cif_value_hkd))
            _fill_field(page, IMPORT_SELECTORS["ref_number"],    new_ref)

            _click_save_draft(page)
            new_udr = _wait_for_confirmation(page)
            return new_udr, new_ref
        finally:
            browser.close()


def process_export(username: str, password: str, data: ExportData) -> str:
    """Returns new_udr."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            _login(page, username, password)
            udr = _find_last_udr(page, EXPORT_FORM_VALUE)

            page.goto(f"{CLONE_BASE_URL}?udr={udr}")
            page.wait_for_load_state("networkidle")

            _fill_field(page, EXPORT_SELECTORS["mawb"],           data.mawb)
            _fill_field(page, EXPORT_SELECTORS["hawb"],           data.hawb)
            _fill_field(page, EXPORT_SELECTORS["flight_number"],  data.flight_number)
            _fill_field(page, EXPORT_SELECTORS["departure_date"], data.departure_date)
            _fill_field(page, EXPORT_SELECTORS["fob_value_hkd"],  str(data.fob_value_hkd))
            _fill_field(page, EXPORT_SELECTORS["packages"],       data.packages)
            _fill_field(page, EXPORT_SELECTORS["customer_ref"],   data.customer_ref)
            _fill_field(page, EXPORT_SELECTORS["quantity_ctm"],   str(data.quantity_ctm))

            _click_save_draft(page)
            return _wait_for_confirmation(page)
        finally:
            browser.close()
