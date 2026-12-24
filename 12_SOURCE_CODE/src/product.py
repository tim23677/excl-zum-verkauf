"""Single source of product facts for documents, images, packages and tests: version, editions, feature matrix, seller data."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "generator"))
import config as C  # noqa: E402 - needs the path above

VERSION = C.VERSION
MAJOR = "V" + VERSION.split(".", maxsplit=1)[0]
PRODUCT = C.PRODUCT
BRAND = C.BRAND
SLOGAN = C.SLOGAN
TIERS = ("lite", "basic", "pro", "ultimate")
NAMES = {"lite": "Lite", "basic": "Basic", "pro": "Professional", "ultimate": "Ultimate"}
ZIPS = {t: f"OPTIVANCE_{NAMES[t].upper()}_FINAL.zip" for t in TIERS}
MASTER = "OPTIVANCE_BUSINESS_CONTROL_PRO_ULTIMATE_COMMERCIAL_MASTER.zip"
ASSISTANT = {"de": "Optivance_Import_Assistent.html", "en": "Optivance_Import_Assistant.html"}

MATRIX = json.loads((HERE / "features.json").read_text(encoding="utf-8"))
SELLER = json.loads((HERE / "seller_config.json").read_text(encoding="utf-8"))


def features(tier, lang, only_new=False):
    """Feature texts of an edition; only_new = those that the next smaller edition does not have."""
    level = TIERS.index(tier)
    return [f[lang] for a in MATRIX["areas"] for f in a["features"] if (TIERS.index(f["from"]) == level if only_new else TIERS.index(f["from"]) <= level)]


def price(tier, lang):
    value = MATRIX["prices_eur"][tier]
    if value == 0:
        return "kostenlos" if lang == "de" else "free"
    return f"{value:.2f}".replace(".", ",") + " EUR" if lang == "de" else f"EUR {value:.2f}"


def seller(key, lang="de"):
    """Seller data, or a clearly marked gap. Nothing is invented."""
    entry = SELLER[key]
    return entry["value"] or f"[{entry['label_' + lang]}: " + ("vom Anbieter einzutragen]" if lang == "de" else "to be entered by the seller]")


def excel_result():
    """Result file of the check with the Excel engine."""
    name = Path("17_EXCEL_COMPATIBILITY_TESTS") / "excel_engine_results.json"
    return json.loads(next(p / name for p in HERE.parents if (p / name).exists()).read_text(encoding="utf-8"))


def generator_hash():
    """Hash of everything that decides about the workbooks; stored with the result of the Excel check."""
    h = hashlib.sha256()
    for p in sorted((HERE / "generator").glob("*.py")):
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def excel_status(lang="de"):
    """What is proven about Microsoft Excel. The automatic check uses the calculation engine of Excel for the web; it is not a test of the
    desktop programs. A result of the desktop test entered by the seller replaces the second sentence."""
    desktop = SELLER["excel_test"]["value"]
    result = excel_result()
    if not result["files"] or any(f["verdict"] != "PASS" for f in result["files"]):
        raise SystemExit("excel_engine_results.json contains a failed check: no text may claim that Excel was checked")
    current = result["version"] == VERSION                       # never claim the check of an older version for this one
    if lang == "de":
        return f"Öffnen und Berechnen mit der Excel-Engine von Microsoft 365 (Web) geprüft{'' if current else ' (Version ' + result['version'] + ')'}. " + (f"Excel für Windows und Mac: {desktop}" if desktop else "Excel für Windows und Mac: noch nicht getestet")
    return f"Opening and calculation checked with the Excel engine of Microsoft 365 (web){'' if current else ' (version ' + result['version'] + ')'}. " + (f"Excel for Windows and Mac: {desktop}" if desktop else "Excel for Windows and Mac: not tested yet")


def missing_seller_data():
    return [k for k, v in SELLER.items() if isinstance(v, dict) and v.get("required") and not v["value"]]
