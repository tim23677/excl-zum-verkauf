#!/usr/bin/env python3
"""One command release build for Business Control Pro V5.

Usage: python3 13_BUILD_SYSTEM/build.py [--skip-media] [--skip-regression] [--from STEP | --only STEP]
Steps: deps, workbooks, verify, tests, security, assets, docs, package, publish.
Work happens in ./build (git-ignored); publish mirrors the results into the numbered repo folders.
Any failing step aborts the build.
"""
import argparse
import datetime as dt
import glob
import hashlib
import importlib.metadata as md
import json
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "12_SOURCE_CODE", "src")
ROOT = os.path.join(REPO, "build")
BSRC = os.path.join(ROOT, "src")
XLSX = os.path.join(ROOT, "out_xlsx")
PY = sys.executable
STEPS = ["deps", "workbooks", "verify", "tests", "security", "assets", "docs", "package", "publish"]
GIT_LIMIT = 95 * 1024 * 1024
PART = 90 * 1024 * 1024
REPORTS = ["00_EXECUTIVE_SUMMARY", "10_QUALITY_ASSURANCE/v5", "14_CHANGELOG", "15_RELEASE_CHECKLIST", "16_OPEN_ITEMS",
           "17_EXCEL_COMPATIBILITY_TESTS", "18_PERFORMANCE_BENCHMARKS", "19_SECURITY_AUDIT", "20_ARCHITECTURE_DOCUMENTATION",
           "21_USER_TESTING", "23_HIGH_PERFORMANCE_EDITION"]
MEDIA_DIRS = ["02_PAYHIP_UPLOAD_READY/payhip_ready", "03_PRODUCT_IMAGES", "04_PRODUCT_VIDEOS", "07_MARKETING_AND_SEO/pinterest"]
RUNTIME = {"xlsxwriter", "openpyxl", "reportlab", "pillow", "cairosvg", "fonttools"}  # needed to build; the rest tests and audits
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "build", ".pytest_cache", ".ruff_cache", ".hypothesis", "-.png")


def run(args, cwd=None, env=None, log=None, check=True):
    print("+", " ".join(os.path.relpath(a, REPO) if a.startswith(REPO) else a for a in args), flush=True)
    res = subprocess.run(args, cwd=cwd, env={**os.environ, **(env or {})}, capture_output=True, text=True)  # nosec B603
    text = res.stdout + res.stderr
    if log:
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, "w", encoding="utf-8") as fh:
            fh.write(text.replace(REPO, "."))
    if check and res.returncode:
        print(text[-4000:])
        sys.exit(f"BUILD ABORTED: exit {res.returncode}")
    return res


def qa(name):
    return os.path.join(ROOT, "qa", name)


def deps():
    with open(os.path.join(REPO, "13_BUILD_SYSTEM", "requirements.txt"), encoding="utf-8") as fh:
        names = [ln.split("=")[0].split(">")[0].strip() for ln in fh if ln.strip() and not ln.startswith("#")]
    components = []
    for n in names:
        try:
            meta = md.metadata(n)
            version = md.version(n)
        except md.PackageNotFoundError:
            sys.exit(f"BUILD ABORTED: missing Python package {n}")
        licence = meta.get("License-Expression") or (meta.get("License") or "see package").splitlines()[0][:80]
        components.append({"type": "library", "name": n, "version": version, "purl": f"pkg:pypi/{n.lower()}@{version}",
                           "licenses": [{"license": {"name": licence}}], "scope": "required" if n in RUNTIME else "optional"})
    for tool in ("node", "soffice", "pdftoppm", "ffmpeg"):
        if not shutil.which(tool):
            sys.exit(f"BUILD ABORTED: missing tool {tool}")
    sbom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": "optivance-business-control-pro", "version": "5.0.0"},
                         "properties": [{"name": "note", "value": "Build-time dependencies only. Customer files contain no third-party libraries."}]},
            "components": components}
    with open(qa("sbom.cdx.json"), "w", encoding="utf-8") as fh:
        json.dump(sbom, fh, indent=1)


def workbooks():
    for d in (BSRC, XLSX, os.path.join(ROOT, "assistant")):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(SRC, BSRC, ignore=IGNORE)
    run([PY, "-I", os.path.join(BSRC, "generator", "release_build.py"), XLSX, "--industries"], log=qa("release_build.log"))
    run([PY, os.path.join(BSRC, "engine", "build_assistant.py"), os.path.join(ROOT, "assistant")])
    import openpyxl
    meta = {}
    for tier in ("lite", "basic", "pro", "ultimate"):
        for lang in ("de", "en"):
            wb = openpyxl.load_workbook(os.path.join(XLSX, f"bcp_{tier}_{lang}_demo.xlsx"), data_only=True)
            meta[f"{tier}_{lang}"] = [[ws.title, str(ws["A1"].value or ws.title), str(ws["A2"].value or "")] for ws in wb]
    os.makedirs(os.path.join(ROOT, "docs_src"), exist_ok=True)
    with open(os.path.join(ROOT, "docs_src", "sheets.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)


def verify():
    res = run([PY, os.path.join(BSRC, "generator", "verify_release.py"), XLSX, os.path.join(ROOT, "tmp_recalc")], log=qa("verify_release.log"))
    print("\n".join(res.stdout.strip().splitlines()[-3:]))


def tests(regression):
    t = os.path.join(SRC, "tests")
    run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_reference_import.py", "test_engine_differential.py",
         "test_v5_workbook.py", "test_assistant_browser.py"], cwd=t, log=qa("pytest_v5.txt"))
    run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_release.py"], cwd=t, env={"BCP_XLSX": XLSX}, log=qa("pytest_release.txt"))
    if regression:
        run([PY, os.path.join(BSRC, "generator", "tests_run.py"), "--out", qa("test_results_v5.json")], cwd=BSRC, log=qa("regression_scenarios.log"))


def security():
    code = [os.path.join(SRC, d) for d in ("generator", "engine", "assets")]
    checks = {
        "bandit": [PY, "-m", "bandit", "-q", "-ll", "-r", *code],
        "ruff": [PY, "-m", "ruff", "check", "--no-cache", "--select", "E9,F,B,S", "--ignore", "S101,S603,S607", SRC],
        "pip_audit": [PY, "-m", "pip_audit", "-r", os.path.join(REPO, "13_BUILD_SYSTEM", "requirements.txt")],
        "detect_secrets": ["detect-secrets", "scan", "--all-files", "--exclude-files",
                           r"(^|/)(build|\.git|\.ruff_cache|\.pytest_cache|\.hypothesis|__pycache__|03_PRODUCT_IMAGES|04_PRODUCT_VIDEOS)/|\.(xlsx|zip|png|mp4|pdf|ttf)$|SHA256SUMS", "."],
    }
    summary = {}
    for name, args in checks.items():
        res = run(args, cwd=REPO, log=qa(f"{name}.txt"), check=False)
        summary[name] = {"exit": res.returncode}
    with open(qa("detect_secrets.txt"), encoding="utf-8") as fh:
        raw = fh.read()
    found = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])["results"]
    summary["detect_secrets"]["findings"] = {k: sorted({x["type"] for x in v}) for k, v in found.items()}
    with open(qa("security_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)
    if summary["bandit"]["exit"]:
        sys.exit("BUILD ABORTED: bandit medium/high findings")


def assets(media):
    a = os.path.join(BSRC, "assets")
    run([PY, "-I", os.path.join(a, "branding.py"), os.path.join(ROOT, "brand")], log=qa("branding.log"))
    if media:
        for d in ("payhip_images", "videos"):
            shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)
        run([PY, "-I", os.path.join(a, "shots.py"), XLSX, os.path.join(ROOT, "payhip_images"), os.path.join(ROOT, "assistant")], log=qa("shots.log"))
        run([PY, "-I", os.path.join(a, "videos.py"), os.path.join(ROOT, "payhip_images"), os.path.join(ROOT, "videos")], log=qa("videos.log"))
        shutil.rmtree(os.path.join(ROOT, "payhip_images", "_pdf"), ignore_errors=True)
    run([PY, "-I", os.path.join(a, "manuals.py"), os.path.join(ROOT, "docs_src", "sheets.json"),
         os.path.join(ROOT, "brand"), os.path.join(ROOT, "manuals")], log=qa("manuals.log"))


def docs():
    master = os.path.join(ROOT, "master")
    shutil.rmtree(master, ignore_errors=True)
    facts = os.path.join(ROOT, "facts.json")
    with open(facts, "w", encoding="utf-8") as fh:
        json.dump({}, fh)
    run([PY, "-I", os.path.join(BSRC, "assets", "docs_gen.py"), os.path.join(ROOT, "payhip_images"), master, facts, XLSX], log=qa("docs_gen.log"))


def package():
    """The master ZIP also carries the repo's reports; they are removed from build/master again so publish never writes old copies back."""
    shutil.rmtree(os.path.join(ROOT, "release"), ignore_errors=True)
    master, added = os.path.join(ROOT, "master"), []
    for folder in REPORTS:
        for base, dirs, files in os.walk(os.path.join(REPO, folder)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                source = os.path.join(base, f)
                target = os.path.join(master, os.path.relpath(source, REPO))
                if not os.path.exists(target):
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    shutil.copyfile(source, target)
                    added.append(target)
    try:
        res = run([PY, "-I", os.path.join(BSRC, "assets", "package.py"), ROOT], log=qa("package.log"))
        print(res.stdout)
    finally:
        for target in added:
            os.remove(target)


def split(path, folder):
    """Write a file above the git size limit as numbered parts."""
    name = os.path.basename(path)
    for old in glob.glob(os.path.join(folder, name + ".part*")):
        os.remove(old)
    parts = []
    with open(path, "rb") as fh:
        while block := fh.read(PART):
            parts.append(f"{name}.part{len(parts) + 1:02d}")
            with open(os.path.join(folder, parts[-1]), "wb") as out:
                out.write(block)
    with open(os.path.join(folder, "ZUSAMMENSETZEN.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# {name} zusammensetzen\n\nDie Datei ist zu groß für Git und liegt in {len(parts)} Teilen vor.\n\n"
                 f"Linux/macOS: `cat {name}.part* > {name}`\n\nWindows (Eingabeaufforderung): `copy /b {'+'.join(parts)} {name}`\n\n"
                 f"SHA-256 der ganzen Datei: `{sha(path)}`\n")
    return parts


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def publish():
    master = os.path.join(ROOT, "master")
    # stale generated media (older numbering) must not stay next to the new files
    for folder in MEDIA_DIRS:
        for base, _, files in os.walk(os.path.join(REPO, folder)):
            for f in files:
                path = os.path.join(base, f)
                if f.lower().endswith((".png", ".jpg", ".mp4", ".srt")) and not os.path.exists(os.path.join(master, os.path.relpath(path, REPO))):
                    os.remove(path)
    old = os.path.join(REPO, "01_PAYHIP_CUSTOMER_PACKAGES")
    for z in glob.glob(os.path.join(old, "*_V4.zip")):
        os.makedirs(os.path.join(old, "V4_archiv"), exist_ok=True)
        os.replace(z, os.path.join(old, "V4_archiv", os.path.basename(z)))
    for d in sorted(os.listdir(master)):
        # generated files overwrite same-named files; hand-written files in these folders stay
        if os.path.isdir(os.path.join(master, d)) and d != "12_SOURCE_CODE":
            shutil.copytree(os.path.join(master, d), os.path.join(REPO, d), dirs_exist_ok=True)
    entries = []
    for z in sorted(glob.glob(os.path.join(ROOT, "release", "*.zip"))):
        name, size = os.path.basename(z), os.path.getsize(z)
        in_repo = size < GIT_LIMIT
        if in_repo:
            folder = "22_RELEASE_MANIFEST" if "COMMERCIAL" in name else "01_PAYHIP_CUSTOMER_PACKAGES"
            os.makedirs(os.path.join(REPO, folder), exist_ok=True)
            shutil.copyfile(z, os.path.join(REPO, folder, name))
        entry = {"file": name, "bytes": size, "sha256": sha(z), "in_git": True}
        if not in_repo:
            os.makedirs(os.path.join(REPO, "22_RELEASE_MANIFEST"), exist_ok=True)
            entry["parts"] = split(z, os.path.join(REPO, "22_RELEASE_MANIFEST"))
        entries.append(entry)
    out = os.path.join(REPO, "22_RELEASE_MANIFEST")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "RELEASE_MANIFEST.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": "5.0.0", "built_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "artifacts": entries}, fh, indent=1)
    q = os.path.join(REPO, "10_QUALITY_ASSURANCE", "v5")
    os.makedirs(q, exist_ok=True)
    for f in sorted(glob.glob(os.path.join(ROOT, "qa", "*"))):
        shutil.copyfile(f, os.path.join(q, os.path.basename(f)))
    os.makedirs(os.path.join(REPO, "19_SECURITY_AUDIT"), exist_ok=True)
    shutil.copyfile(qa("sbom.cdx.json"), os.path.join(REPO, "19_SECURITY_AUDIT", "sbom.cdx.json"))
    tracked = []
    for base, dirs, files in os.walk(REPO):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "build", "__pycache__", ".pytest_cache", ".ruff_cache", ".hypothesis"))
        tracked += [os.path.relpath(os.path.join(base, f), REPO).replace(os.sep, "/") for f in files]
    with open(os.path.join(REPO, "SHA256SUMS.txt"), "w", encoding="utf-8") as fh:
        fh.write("".join(f"{sha(os.path.join(REPO, r))}  {r}\n" for r in sorted(tracked) if r != "SHA256SUMS.txt"))
    for e in entries:
        print(e["file"], e["bytes"], f"in {len(e['parts'])} parts" if "parts" in e else "in git")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-media", action="store_true", help="reuse images and videos already in ./build")
    ap.add_argument("--skip-regression", action="store_true", help="skip the long scenario suites")
    ap.add_argument("--from", dest="start", choices=STEPS, default="deps")
    ap.add_argument("--only", choices=STEPS)
    a = ap.parse_args()
    fns = {"deps": deps, "workbooks": workbooks, "verify": verify, "tests": lambda: tests(not a.skip_regression),
           "security": security, "assets": lambda: assets(not a.skip_media), "docs": docs, "package": package, "publish": publish}
    for step in ([a.only] if a.only else STEPS[STEPS.index(a.start):]):
        print(f"=== {step} ===", flush=True)
        os.makedirs(os.path.join(ROOT, "qa"), exist_ok=True)
        if step in ("assets", "docs", "package"):  # these run from the copy; refresh it so --only never uses old sources
            shutil.copytree(SRC, BSRC, ignore=IGNORE, dirs_exist_ok=True)
        fns[step]()
    print("BUILD OK")


if __name__ == "__main__":
    main()
