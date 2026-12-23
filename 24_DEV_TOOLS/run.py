#!/usr/bin/env python3
"""Runs the development tools of this folder. Install them once with 24_DEV_TOOLS/setup.sh.

    python3 24_DEV_TOOLS/run.py                      all checks except mutation (about 3 minutes)
    python3 24_DEV_TOOLS/run.py format bank          only some
    python3 24_DEV_TOOLS/run.py mutation             StrykerJS over the whole import engine (long)
    python3 24_DEV_TOOLS/run.py mutation --files engine/match.js

format     Open XML SDK (Microsoft): do the workbooks follow the Excel file format?
bank       sample statements and the independent MT940 reader
property   fast-check: random input against rules that must always hold
access     axe-core: accessibility of the assistant
browsers   assistant tests in Chromium, Firefox and WebKit
workflows  zizmor: security of the GitHub workflows
mutation   StrykerJS: which faults in the engine do the tests miss?

Workbooks come from build/out_xlsx when it exists, otherwise from the published packages in 01_PAYHIP_CUSTOMER_PACKAGES; --books chooses another folder.
"""
import argparse
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO, SRC = HERE.parent, HERE.parent / "12_SOURCE_CODE" / "src"
VENV = HERE / ".venv" / "bin"
PY = str(VENV / "python") if (VENV / "python").exists() else sys.executable
ENV = {**os.environ, "PATH": os.pathsep.join([str(VENV), str(VENV.parent / "dotnet"), os.environ["PATH"]]), "PYTHONDONTWRITEBYTECODE": "1", "DOTNET_CLI_TELEMETRY_OPTOUT": "1"}
DLL = HERE / "excel_format" / "bin" / "Release" / "net10.0" / "excel_format.dll"
PYTEST = [PY, "-m", "pytest", "-o", "addopts=", "-q", "-rxsf", "-p", "no:cacheprovider"]


def call(cmd, cwd=REPO, **env):
    print("  $", " ".join(str(c) for c in cmd)[:180], flush=True)
    return subprocess.run([str(c) for c in cmd], cwd=cwd, env={**ENV, **env}).returncode == 0  # nosec B603


def books(chosen, tmp):
    """Folder with the workbooks to examine."""
    built = REPO / "build" / "out_xlsx"
    if chosen:
        return chosen.resolve()
    if any(built.glob("*.xlsx")):
        return built
    for package in sorted((REPO / "01_PAYHIP_CUSTOMER_PACKAGES").glob("*.zip")):
        with zipfile.ZipFile(package) as z:
            for n in z.namelist():
                if n.endswith(".xlsx"):
                    (tmp / Path(n).name).write_bytes(z.read(n))
    return tmp


def format_(a):
    files = sorted(a.folder.glob("*.xlsx"))
    print(f"    {len(files)} workbooks from {a.folder}")
    return bool(files) and call([*PYTEST, HERE / "tests" / "test_excel_format.py"]) and call(["dotnet", DLL, *files])


def bank(_a):
    return call([*PYTEST, HERE / "tests" / "test_bank_files.py"])


def property_(_a):
    return call(["node", "--test", "--test-reporter=spec", HERE / "tests" / "engine.property.test.js"])


def access(_a):
    return call([*PYTEST, HERE / "tests" / "test_accessibility.py"])


def browsers(a):
    results = [call([*PYTEST, "test_assistant_browser.py"], cwd=SRC / "tests", BCP_BROWSERS=b, BCP_XLSX=str(a.folder)) for b in a.browser]
    return all(results)


def workflows(_a):
    return call(["zizmor", "--offline", REPO / ".github"])


def mutation(a):
    env = {"BCP_MUTATE": a.files} if a.files else {}
    return call([HERE / "node_modules" / ".bin" / "stryker", "run", HERE / "stryker.config.mjs"], cwd=SRC, **env)


CHECKS = {"format": format_, "bank": bank, "property": property_, "access": access, "browsers": browsers, "workflows": workflows, "mutation": mutation}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("checks", nargs="*", metavar="check", help=", ".join(CHECKS))
    ap.add_argument("--books", type=Path)
    ap.add_argument("--browser", action="append", choices=("chromium", "firefox", "webkit"))
    ap.add_argument("--files", help="mutation: comma separated files or ranges, for example engine/match.js:1-60")
    a = ap.parse_args()
    if unknown := set(a.checks) - set(CHECKS):
        ap.error(f"unknown: {', '.join(sorted(unknown))}")
    a.browser = a.browser or ["chromium", "firefox", "webkit"]
    names = a.checks or [n for n in CHECKS if n != "mutation"]
    if not (HERE / "node_modules").exists() or not DLL.exists() or not shutil.which("zizmor", path=ENV["PATH"]):
        print("Tools are missing. Run 24_DEV_TOOLS/setup.sh first.")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        a.folder, results = books(a.books, Path(tmp)), {}
        for n in names:
            print(f"[{n}]", flush=True)
            results[n] = CHECKS[n](a)
    print("\n" + "\n".join(f"{'ok    ' if ok else 'FAILED'} {n}" for n, ok in results.items()))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
