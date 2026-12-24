"""Central project configuration for Business Control Pro (no environment-specific paths)."""
import datetime as dt
import os
from pathlib import Path

VERSION = "6.2.0"
RELEASED = dt.datetime(2026, 12, 23)   # fixed creation date inside all files, so that the same sources give the same bytes
MAX_TAX_RATE = 0.30          # default of the editable upper limit for tax rates (highest standard VAT rate in the EU: 27 %)
PRODUCT = "Business Control Pro"
BRAND = "Optivance Digital"
SLOGAN = "Smart Tools. Better Business."
YEAR = 2026

# ---- paths: everything is relative to the project root (= parent of this package folder)
PKG_DIR = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("BCP_ROOT", PKG_DIR.parent)).resolve()
BUILD_DIR = ROOT / "build"
XLSX_DIR = BUILD_DIR / "xlsx"
RECALC_DIR = BUILD_DIR / "recalc"
REPORT_DIR = BUILD_DIR / "reports"


def ensure_dirs():
    for d in (BUILD_DIR, XLSX_DIR, RECALC_DIR, REPORT_DIR):
        d.mkdir(parents=True, exist_ok=True)


# ---- corporate design (dark blue / white / emerald / soft greys)
NAVY = "#0B2545"
NAVY2 = "#16406B"
EMERALD = "#0E9F6E"
EMERALD_PALE = "#DDF5EB"
INK = "#1F2937"
GREY = "#64748B"
LIGHT = "#F1F5F9"
MID = "#CBD5E1"
WHITE = "#FFFFFF"
AMBER = "#D97706"
RED = "#B91C1C"
PALE_RED = "#FDE2E1"
PALE_YEL = "#FEF3C7"
PALE_GRN = "#DCFCE7"
PALE_BLUE = "#E0ECF8"

# ---- currencies: display only, no conversion. code -> (DE number format, EN number format)
CURRENCIES = {
    "EUR": ('#,##0.00 "€"', '"€"#,##0.00'),
    "USD": ('#,##0.00 "$"', '"$"#,##0.00'),
    "GBP": ('#,##0.00 "£"', '"£"#,##0.00'),
    "CHF": ('#,##0.00 "CHF"', '"CHF "#,##0.00'),
    "CAD": ('#,##0.00 "CA$"', '"CA$"#,##0.00'),
    "AUD": ('#,##0.00 "A$"', '"A$"#,##0.00'),
    "SEK": ('#,##0.00 "kr"', '"kr "#,##0.00'),
    "PLN": ('#,##0.00 "zł"', '"zł "#,##0.00'),
}
CURRENCY_CODES = list(CURRENCIES)

TIERS = ("basic", "pro", "ultimate")
TIER_NAME = {"basic": "Basic", "pro": "Professional", "ultimate": "Ultimate", "lite": "Lite"}
LANGS = ("de", "en")
MODES = ("blank", "demo")


def excel_checked():
    """Version whose workbooks were checked with the Excel engine of Microsoft 365, or None when the result file is not at hand."""
    import json
    from pathlib import Path
    for folder in Path(__file__).resolve().parents:
        found = folder / "17_EXCEL_COMPATIBILITY_TESTS" / "excel_engine_results.json"
        if found.exists():
            return json.loads(found.read_text(encoding="utf-8"))["version"]
    return None
