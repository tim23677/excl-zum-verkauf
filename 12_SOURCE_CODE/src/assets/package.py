"""Build the four customer ZIPs, the Payhip seller folders and the commercial master ZIP; unpack and verify every ZIP.

Usage: python3 -I package.py BUILD_DIR
Run by build.py, which fills BUILD_DIR/commercial before. ZIPs are deterministic: sorted entries, fixed timestamps and permissions.
"""
import csv
import glob
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1]), str(HERE.parents[1] / "generator")]
import excel_rules  # noqa: E402 - needs the path above

import product as PR  # noqa: E402 - needs the path above

STAMP = PR.C.RELEASED.timetuple()[:6]
SKIP_DIRS = {"__pycache__", "build", ".ruff_cache", ".pytest_cache", ".hypothesis"}
TOOLS = {"de": "Optivance_Umzug_und_Sicherung.html", "en": "Optivance_Move_and_Backup.html"}
FOLDER = {"de": "Deutsch", "en": "English"}
VIDEOS = {"lite": ["lite_trailer", "setup_tutorial"], "basic": ["basic_trailer", "setup_tutorial", "upgrade_tutorial"],
          "pro": ["professional_trailer", "professional_overview", "bank_import_tutorial", "upgrade_tutorial"],
          "ultimate": ["ultimate_trailer", "ultimate_overview", "ultimate_tutorial", "bank_import_tutorial"]}
# nothing of this may ever reach a customer
FORBIDDEN = re.compile(r"\.(py|js|json|pyc|log|git\w*|xlsm)$|(^|/)(src|tests|build|node_modules)/|SELLER|seller_", re.IGNORECASE)


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def walk(root):
    out = []
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        out += [os.path.relpath(os.path.join(base, f), root).replace(os.sep, "/") for f in files if not f.endswith(".pyc")]
    return sorted(out)


def sums(root):
    text = "".join(f"{sha(os.path.join(root, r))}  {r}\n" for r in walk(root) if r != "SHA256SUMS.txt")
    Path(root, "SHA256SUMS.txt").write_text(text, encoding="utf-8")


def mkzip(root, target, prefix):
    with zipfile.ZipFile(target, "w") as z:
        for rel in walk(root):
            info = zipfile.ZipInfo(f"{prefix}/{rel}", date_time=STAMP)
            info.external_attr = 0o644 << 16
            info.create_system = 3
            info.compress_type = zipfile.ZIP_STORED if rel.lower().endswith((".zip", ".mp4", ".xlsx", ".png")) else zipfile.ZIP_DEFLATED
            z.writestr(info, Path(root, rel).read_bytes())


def verify(target):
    """Unpack into a new empty directory and compare every file with SHA256SUMS.txt."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(target) as z:
        if z.testzip() is not None:
            raise SystemExit(f"damaged ZIP {target}")
        bad = [n for n in z.namelist() if n.startswith("/") or ".." in n.split("/")]
        if bad:
            raise SystemExit(f"unsafe paths {bad[:3]}")
        z.extractall(tmp)
        top = os.path.join(tmp, os.listdir(tmp)[0])
        listed = dict(reversed(line.split("  ", 1)) for line in Path(top, "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if line.strip())
        present = set(walk(top)) - {"SHA256SUMS.txt"}
        wrong = (present ^ set(listed)) | {r for r, d in listed.items() if r in present and sha(os.path.join(top, r)) != d}
        if wrong:
            raise SystemExit(f"{target}: files differ from SHA256SUMS.txt: {sorted(wrong)[:5]}")
        # the V5 sample files for the tests of moving data keep their old faults on purpose
        broken = {r: found for r in present if r.endswith(".xlsx") and "/tests/fixtures/" not in r and (found := excel_rules.problems(os.path.join(top, r)))}
        if broken:
            raise SystemExit(f"{target}: Excel would report damaged files: {broken}")
        return len(present) + 1


def copy(src, folder, name=None):
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(src, os.path.join(folder, name or os.path.basename(src)))


def readme(tier):
    bank = tier in ("pro", "ultimate")
    lines = [f"# {PR.PRODUCT} {PR.NAMES[tier]} {PR.VERSION}", "", "## Deutsch", "", "1. ZIP vollständig entpacken und den Ordner `Deutsch` öffnen.",
             f"2. `bcp_{tier}_de_blank.xlsx` ist leer für Ihre Zahlen, `…_demo.xlsx` enthält erfundene Beispiele." + ("" if tier == "lite" else " Branchen-Beispiele liegen im Unterordner."),
             "3. Kopie der leeren Datei anlegen und den Schritten auf der Startseite folgen.",
             f"4. `{PR.ASSISTANT['de']}` prüft Kontoauszüge und übernimmt sie; mit `Beispiel_Kontoauszug.csv` und der Demo-Datei können Sie das ausprobieren." if bank
             else f"4. `{TOOLS['de']}` zieht Daten aus V5 oder in eine größere Edition um und prüft Sicherungen.",
             "", "Makrofrei, ohne Internetverbindung. Werkzeug für Planung und Controlling, keine Buchhaltungssoftware, keine Steuer- oder Rechtsberatung.",
             "Berechnung geprüft mit LibreOffice. " + PR.excel_status("de") + ".", "Support: " + PR.seller("email"),
             "", "## English", "", "1. Extract the whole ZIP and open the folder `English`.",
             f"2. `bcp_{tier}_en_blank.xlsx` is empty for your figures, `…_demo.xlsx` contains invented examples." + ("" if tier == "lite" else " Industry examples are in the subfolder."),
             "3. Make a copy of the empty file and follow the steps on the start page.",
             f"4. `{PR.ASSISTANT['en']}` checks bank statements and takes them over; try it with `Sample_Bank_Statement.csv` and the demo file." if bank
             else f"4. `{TOOLS['en']}` moves data from V5 or into a larger edition and checks backups.",
             "", "Macro-free, no internet connection. A planning and controlling tool, not accounting software, not tax or legal advice.",
             "Calculation verified with LibreOffice. " + PR.excel_status("en") + ".", "Support: " + PR.seller("email", "en"), ""]
    return "\n".join(lines)


def customer(root, work, tier):
    d = os.path.join(work, PR.ZIPS[tier][:-4])
    for lang, folder in FOLDER.items():
        files = sorted(glob.glob(os.path.join(root, "out_xlsx", f"bcp_{tier}_{lang}_*.xlsx")))
        if len(files) != (2 if tier == "lite" else 7):
            raise SystemExit(f"{tier} {lang}: unexpected number of workbooks {len(files)}")
        for f in files:
            copy(f, os.path.join(d, folder, ("Branchen-Beispiele" if lang == "de" else "Industry examples") if "_industry_" in f else ""))
        copy(os.path.join(root, "manuals", f"quickstart_{lang}.pdf"), os.path.join(d, folder))
        if tier != "lite":
            copy(os.path.join(root, "manuals", f"manual_{tier}_{lang}.pdf"), os.path.join(d, folder))
        if tier in ("pro", "ultimate"):
            copy(os.path.join(root, "assistant", PR.ASSISTANT[lang]), os.path.join(d, folder))
            copy(os.path.join(root, "payhip_images", "_samples", "Beispiel_Kontoauszug.csv" if lang == "de" else "Sample_Bank_Statement.csv"), os.path.join(d, folder))
        else:
            copy(os.path.join(root, "assistant", TOOLS[lang]), os.path.join(d, folder))
    Path(d, "README_LIESMICH.md").write_text(readme(tier), encoding="utf-8")
    bad = [r for r in walk(d) if FORBIDDEN.search(r)]
    if bad:
        raise SystemExit(f"internal files in customer package: {bad}")
    sums(d)
    return d


def seller_folder(root, m, tier, zip_path):
    """payhip_ready/<tier>: everything needed for one Payhip product, described in product.json and checked afterwards."""
    base = os.path.join(m, "02_PAYHIP_UPLOAD_READY", "payhip_ready", tier)
    copy(zip_path, base)
    for lang in ("de", "en"):
        copy(os.path.join(m, "06_PRODUCT_DESCRIPTIONS", f"description_{tier}_{lang}.md"), base, f"description_{lang}.md")
    with open(os.path.join(root, "payhip_images", "alt_texts.csv"), encoding="utf-8") as fh:
        alts = [r for r in csv.DictReader(fh) if r["edition"] == tier]
    images = []
    for r in sorted(alts, key=lambda r: r["file"]):
        copy(os.path.join(root, "payhip_images", r["file"]), os.path.join(base, "images"))
        images.append({"file": "images/" + r["file"], "lang": r["lang"], "alt": r["alt"]})
    copy(os.path.join(root, "payhip_images", f"{tier}_de_00_hero.png"), base, "cover.png")
    copy(os.path.join(root, "payhip_images", f"{tier}_en_00_hero.png"), base, "cover_en.png")
    with open(os.path.join(base, "alt_texts.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        csv.writer(fh, delimiter=";").writerows([["Datei", "Sprache", "Alt-Text"], *([i["file"], i["lang"], i["alt"]] for i in images)])
    import docs_gen as DG
    seo = DG.SEO[tier]
    facts = {"product": f"{PR.PRODUCT} {PR.NAMES[tier]}", "version": PR.VERSION, "price_proposal_eur": PR.MATRIX["prices_eur"][tier], "file": PR.ZIPS[tier], "sha256": sha(zip_path), "bytes": os.path.getsize(zip_path),
             "cover": {"de": "cover.png", "en": "cover_en.png"}, "images": images, "descriptions": {"de": "description_de.md", "en": "description_en.md"},
             "videos": [f"../../../04_PRODUCT_VIDEOS/{v}_{lang}.mp4" for v in VIDEOS[tier] for lang in ("de", "en")],
             "seo": {"title_de": seo[0], "title_en": seo[1], "keywords": [k.strip() for k in seo[2].split(",")]},
             "compatibility": {"format": "xlsx, macro-free", "libreoffice": "calculated and verified", "microsoft_excel": PR.excel_status("en"), "google_sheets": "not supported"},
             "features_de": PR.features(tier, "de"), "features_en": PR.features(tier, "en")}
    Path(base, "product.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    Path(base, "product_sheet.md").write_text("\n".join([
        f"# {facts['product']} {PR.VERSION}", "", f"- **Produktname:** {facts['product']} – {seo[0]}", f"- **Product name:** {facts['product']} – {seo[1]}", f"- **Preisvorschlag:** {PR.price(tier, 'de')}",
        f"- **Kundendatei:** `{PR.ZIPS[tier]}`, {facts['bytes'] / 1e6:.1f} MB", f"- **SHA-256:** `{facts['sha256']}`", "- **Titelbild:** `cover.png` (Englisch: `cover_en.png`)", f"- **Bilder:** {len(images)} in `images/`, Alt-Texte in `alt_texts.csv`",
        "- **Beschreibung:** `description_de.md`, `description_en.md`", "- **Videos (Ordner `04_PRODUCT_VIDEOS`):** " + ", ".join(f"`{v}`" for v in VIDEOS[tier]), f"- **Suchbegriffe:** {seo[2]}",
        "- **Kompatibilität:** .xlsx ohne Makros, mit LibreOffice berechnet und geprüft. " + PR.excel_status("de"), f"- **Support:** {PR.seller('email')}", "",
        "## Vor dem Veröffentlichen", "", "- [ ] Anbieterdaten in `seller_config.json` ausgefüllt und neu gebaut", "- [ ] Test in Excel für Windows oder Mac durchgeführt", "- [ ] Rechtstexte geprüft, Widerrufsfunktion geklärt",
        "- [ ] Prüfsumme der hochgeladenen Datei verglichen", "- [ ] Testkauf und ZIP entpackt", ""]), encoding="utf-8")
    check_seller_folder(base)


def check_seller_folder(base):
    """Every path and version in product.json must be true; used by the build and by the tests."""
    facts = json.loads(Path(base, "product.json").read_text(encoding="utf-8"))
    paths = [facts["file"], *facts["cover"].values(), *facts["descriptions"].values(), *facts["videos"], *(i["file"] for i in facts["images"])]
    missing = [p for p in paths if not Path(base, p).exists()]
    if missing:
        raise SystemExit(f"{base}: missing {missing[:5]}")
    if facts["version"] != PR.VERSION or facts["sha256"] != sha(os.path.join(base, facts["file"])) or facts["file"] != PR.ZIPS[Path(base).name]:
        raise SystemExit(f"{base}: version or checksum is wrong")
    if any(not i["alt"] for i in facts["images"]):
        raise SystemExit(f"{base}: image without alternative text")
    return len(paths)


def master(root, customers):
    m = os.path.join(root, "commercial")          # copy of BUILD_DIR/master plus the reports, made by build.py
    for f in sorted(glob.glob(os.path.join(root, "videos", "*"))):
        copy(f, os.path.join(m, "04_PRODUCT_VIDEOS"))
    for f in sorted(x for x in glob.glob(os.path.join(root, "payhip_images", "*")) if os.path.isfile(x)):
        copy(f, os.path.join(m, "03_PRODUCT_IMAGES"))
    for tier, path in customers.items():
        copy(path, os.path.join(m, "01_PAYHIP_CUSTOMER_PACKAGES"))
        seller_folder(root, m, tier, path)
    shutil.copytree(os.path.join(root, "brand"), os.path.join(m, "05_BRANDING"), dirs_exist_ok=True)
    copy(os.path.join(root, "manuals", "brand_handbook.pdf"), os.path.join(m, "05_BRANDING"))
    shutil.copytree(os.path.join(root, "src"), os.path.join(m, "12_SOURCE_CODE", "src"), dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_DIRS, "*.pyc"))
    sums(m)
    return m


def main():
    root = os.path.abspath(sys.argv[1])
    out, customers = os.path.join(root, "release"), {}
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        for tier in PR.TIERS:
            d = customer(root, work, tier)
            customers[tier] = os.path.join(out, PR.ZIPS[tier])
            mkzip(d, customers[tier], os.path.basename(d))
            print(PR.ZIPS[tier], "files", verify(customers[tier]), "bytes", os.path.getsize(customers[tier]))
    target = os.path.join(out, PR.MASTER)
    mkzip(master(root, customers), target, PR.MASTER[:-4])
    print(PR.MASTER, "files", verify(target), "bytes", os.path.getsize(target), "sha256", sha(target))


if __name__ == "__main__":
    main()
