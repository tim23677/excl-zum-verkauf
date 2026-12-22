"""Single source of product facts for documents, images, packages and tests: version, editions, feature matrix, seller data."""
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
ZIPS = {t: f"OPTIVANCE_{NAMES[t].upper()}_{MAJOR}.zip" for t in TIERS}
MASTER = f"OPTIVANCE_BUSINESS_CONTROL_PRO_{MAJOR}_DIAMOND_COMMERCIAL_MASTER.zip"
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


def missing_seller_data():
    return [k for k, v in SELLER.items() if isinstance(v, dict) and v.get("required") and not v["value"]]
