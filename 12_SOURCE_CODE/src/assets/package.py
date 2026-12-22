"""Assemble the four customer ZIPs and the commercial master ZIP, then unpack and verify each.

Usage: python3 -I package.py V4_ROOT
Run docs_gen.py first (it fills V4_ROOT/master with the text folders).
ZIPs are deterministic: sorted entries, fixed timestamps and permissions.
"""
import glob
import hashlib
import os
import shutil
import sys
import tempfile
import zipfile

STAMP = (2026, 12, 21, 0, 0, 0)
EDITIONS = {"lite": "LITE", "basic": "BASIC", "pro": "PROFESSIONAL", "ultimate": "ULTIMATE"}
SKIP_DIRS = {"__pycache__", "build", ".ruff_cache", ".pytest_cache"}
SKIP_FILES = {"-.png"}
MASTER = "OPTIVANCE_BUSINESS_CONTROL_PRO_V4_COMMERCIAL_MASTER"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def walk(root):
    out = []
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            if f not in SKIP_FILES and not f.endswith(".pyc"):
                out.append(os.path.relpath(os.path.join(base, f), root).replace(os.sep, "/"))
    return sorted(out)


def sums(root):
    lines = [f"{sha(os.path.join(root, r))}  {r}" for r in walk(root) if r != "SHA256SUMS.txt"]
    with open(os.path.join(root, "SHA256SUMS.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def mkzip(root, target, prefix):
    with zipfile.ZipFile(target, "w") as z:
        for rel in walk(root):
            info = zipfile.ZipInfo(f"{prefix}/{rel}", date_time=STAMP)
            info.external_attr = 0o644 << 16
            packed = rel.lower().endswith((".zip", ".mp4", ".xlsx", ".png"))
            info.compress_type = zipfile.ZIP_STORED if packed else zipfile.ZIP_DEFLATED
            with open(os.path.join(root, rel), "rb") as fh:
                z.writestr(info, fh.read())


def verify(target):
    """Unpack into a new empty directory and compare every file with SHA256SUMS.txt."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(target) as z:
        assert z.testzip() is None, target
        for n in z.namelist():
            assert not n.startswith("/") and ".." not in n.split("/"), n
        z.extractall(tmp)
        top = os.path.join(tmp, os.listdir(tmp)[0])
        with open(os.path.join(top, "SHA256SUMS.txt"), encoding="utf-8") as fh:
            listed = dict(reversed(line.rstrip("\n").split("  ", 1)) for line in fh if line.strip())
        present = set(walk(top)) - {"SHA256SUMS.txt"}
        assert present == set(listed), (present ^ set(listed))
        for rel, digest in listed.items():
            assert sha(os.path.join(top, rel)) == digest, rel
        return len(present) + 1


def copy(src, dstdir, name=None):
    os.makedirs(dstdir, exist_ok=True)
    shutil.copyfile(src, os.path.join(dstdir, name or os.path.basename(src)))


README = """# Business Control Pro {name} (V4)

## Deutsch
1. ZIP vollständig entpacken.
2. Ordner `Deutsch` öffnen. Dateien mit `blank` sind leer für eigene Daten, `demo` enthält erfundene Beispieldaten{ind}.
3. Vor der ersten Eingabe eine Kopie der leeren Datei speichern.
4. {docs}

Die Dateien sind makrofrei (.xlsx). Sie sind ein Controlling-Werkzeug und keine Buchhaltungssoftware, Steuer- oder Rechtsberatung.
Die Berechnungen wurden mit LibreOffice geprüft; ein Test in Microsoft Excel steht noch aus.

## English
1. Extract the whole ZIP.
2. Open the folder `English`. Files with `blank` are empty for your data, `demo` contains invented sample data{ind_en}.
3. Keep a copy of the blank file before your first entry.
4. {docs_en}

The files are macro-free (.xlsx). They are a controlling tool, not accounting software, tax or legal advice.
Calculations were verified with LibreOffice; a test in Microsoft Excel is still pending.
"""


def customer(root, work, tier):
    name = EDITIONS[tier]
    d = os.path.join(work, f"OPTIVANCE_{name}_V4")
    industry = False
    for lang, folder in (("de", "Deutsch"), ("en", "English")):
        files = sorted(glob.glob(os.path.join(root, "out_xlsx", f"bcp_{tier}_{lang}_*.xlsx")))
        assert len(files) >= 2, (tier, lang, files)
        for f in files:
            sub = ""
            if "_industry_" in f:
                industry = True
                sub = "Branchen-Demos" if lang == "de" else "Industry demos"
            copy(f, os.path.join(d, folder, sub))
        if tier != "lite":
            copy(os.path.join(root, "manuals", f"manual_{tier}_{lang}.pdf"), os.path.join(d, folder))
        copy(os.path.join(root, "manuals", f"quickstart_{lang}.pdf"), os.path.join(d, folder))
    paid = tier != "lite"
    with open(os.path.join(d, "README_LIESMICH.md"), "w", encoding="utf-8") as fh:
        fh.write(README.format(
            name=name.title(),
            ind="; Branchen-Demos liegen im Unterordner" if industry else "",
            ind_en="; industry demos are in the subfolder" if industry else "",
            docs="Schnellstart und Handbuch (PDF) lesen." if paid else "Schnellstart (PDF) lesen.",
            docs_en="Read the quick start and the manual (PDF)." if paid else "Read the quick start (PDF)."))
    sums(d)
    return d


def video_scripts(vdir, target):
    lines = ["# Videoskripte (aus den Untertiteldateien)", "", "Alle Videos sind ohne Ton. Für eine spätere Vertonung können diese Texte als Sprecherskript dienen.", ""]
    for srt in sorted(glob.glob(os.path.join(vdir, "*.srt"))):
        with open(srt, encoding="utf-8") as fh:
            lines += [f"## {os.path.basename(srt)[:-4]}", "", "```", fh.read().strip(), "```", ""]
    with open(target, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


BUILD_README = """# Build-System

Voraussetzungen: Python 3.13, LibreOffice 24.2 (headless), ffmpeg, Schriftart Liberation Sans, Pakete aus `requirements.txt`.

Reihenfolge (Pfade relativ zu `12_COMPLETE_SOURCE_CODE/src`):
1. `python3 -I generator/release_build.py OUT_XLSX --industries`
2. `python3 -I generator/tests_run.py --out test_results.json` (mit `--load` zusätzlich Lasttests)
3. `BCP_XLSX=OUT_XLSX python3 -m pytest tests/test_release.py`
4. `assets/branding.py`, `assets/shots.py`, `assets/manuals.py`, `assets/videos.py`
5. `python3 -I assets/docs_gen.py IMG_DIR OUT_DIR facts.json OUT_XLSX`
6. `python3 -I assets/package.py V4_ROOT`

Support-Kontakt und Anbieterdaten stehen als Platzhalter in `assets/manuals.py` und `assets/docs_gen.py`; nach dem Eintragen Schritte 4 bis 6 wiederholen.
"""
REQUIREMENTS = "xlsxwriter==3.2.9\nopenpyxl==3.1.5\nreportlab==5.0.1\npillow>=12\ncairosvg==2.9.1\nfonttools==4.67.0\npytest==9.1.1\n"


def master(root, customers):
    m = os.path.join(root, "master")
    z01 = os.path.join(m, "01_PAYHIP_CUSTOMER_PACKAGES")
    for f in customers:
        copy(f, z01)
    for f in sorted(x for x in glob.glob(os.path.join(root, "payhip_images", "*")) if os.path.isfile(x)):
        copy(f, os.path.join(m, "03_PRODUCT_IMAGES"))
        ed = os.path.basename(f).split("_")[0]
        if ed in EDITIONS:
            copy(f, os.path.join(m, "02_PAYHIP_UPLOAD_READY", "payhip_ready", ed, "images"))
    for ed in EDITIONS:
        for f in glob.glob(os.path.join(m, "06_PRODUCT_DESCRIPTIONS", f"description_{ed}_*.md")):
            copy(f, os.path.join(m, "02_PAYHIP_UPLOAD_READY", "payhip_ready", ed))
    vdir = os.path.join(root, "videos")
    for f in sorted(glob.glob(os.path.join(vdir, "*"))):
        if f.endswith((".mp4", ".srt", ".json")):
            copy(f, os.path.join(m, "04_PRODUCT_VIDEOS"))
    video_scripts(vdir, os.path.join(m, "04_PRODUCT_VIDEOS", "VIDEO_SCRIPTS.md"))
    shutil.copytree(os.path.join(root, "brand"), os.path.join(m, "05_BRANDING"), dirs_exist_ok=True)
    copy(os.path.join(root, "manuals", "brand_handbook.pdf"), os.path.join(m, "05_BRANDING"))
    for f in sorted(glob.glob(os.path.join(root, "qa", "*"))) + [os.path.join(root, "SOLL_IST_MATRIX_V3.md")]:
        if os.path.isfile(f):
            copy(f, os.path.join(m, "10_QUALITY_ASSURANCE"))
    shutil.copytree(os.path.join(root, "src"), os.path.join(m, "12_COMPLETE_SOURCE_CODE", "src"), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(*SKIP_DIRS, *SKIP_FILES, "*.pyc"))
    shutil.copytree(os.path.join(root, "docs_src"), os.path.join(m, "12_COMPLETE_SOURCE_CODE", "docs_src"), dirs_exist_ok=True)
    b = os.path.join(m, "13_BUILD_SYSTEM")
    os.makedirs(b, exist_ok=True)
    for name, text in (("README_BUILD.md", BUILD_README), ("requirements.txt", REQUIREMENTS)):
        with open(os.path.join(b, name), "w", encoding="utf-8") as fh:
            fh.write(text)
    sums(m)
    return m


def main():
    root = os.path.abspath(sys.argv[1])
    out = os.path.join(root, "release")
    os.makedirs(out, exist_ok=True)
    customers = []
    with tempfile.TemporaryDirectory() as work:
        for tier, name in EDITIONS.items():
            d = customer(root, work, tier)
            target = os.path.join(out, f"OPTIVANCE_{name}_V4.zip")
            mkzip(d, target, os.path.basename(d))
            print(os.path.basename(target), "files", verify(target), "bytes", os.path.getsize(target))
            customers.append(target)
    m = master(root, customers)
    target = os.path.join(out, MASTER + ".zip")
    mkzip(m, target, MASTER)
    print(os.path.basename(target), "files", verify(target), "bytes", os.path.getsize(target), "sha256", sha(target))


if __name__ == "__main__":
    main()
