#!/usr/bin/env python3
"""One-command release build of Business Control Pro.

    python3 13_BUILD_SYSTEM/build.py                    everything
    python3 13_BUILD_SYSTEM/build.py --list             show the steps
    python3 13_BUILD_SYSTEM/build.py --only docs        one step
    python3 13_BUILD_SYSTEM/build.py --from docs        this step and all later ones
    python3 13_BUILD_SYSTEM/build.py --skip-regression  without the long scenario suite (about 20 minutes)

Work happens in ./build (not in git). A failing step stops the build. Every step records the fingerprint of the sources it used;
packaging refuses to run when an earlier step was made from other sources, so stale files cannot reach a package.
"""
import argparse
import hashlib
import importlib.metadata as md
import json
import os
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "12_SOURCE_CODE" / "src"
ROOT = REPO / "build"
COPY = ROOT / "src"
XLSX = ROOT / "out_xlsx"
QA = ROOT / "qa"
PY = sys.executable
sys.path.insert(0, str(SRC))
import product as PR  # noqa: E402 - needs the path above

GIT_LIMIT, PART = 95 * 1024 * 1024, 90 * 1024 * 1024
REPORTS = ["00_EXECUTIVE_SUMMARY", "10_QUALITY_ASSURANCE/v6", "14_CHANGELOG", "15_RELEASE_CHECKLIST", "16_OPEN_ITEMS", "18_PERFORMANCE_BENCHMARKS", "19_SECURITY_AUDIT", "20_ARCHITECTURE_DOCUMENTATION", "21_USER_TESTING", "23_HIGH_PERFORMANCE_EDITION", "13_BUILD_SYSTEM"]
GENERATED = ["01_PAYHIP_CUSTOMER_PACKAGES", "02_PAYHIP_UPLOAD_READY", "03_PRODUCT_IMAGES", "04_PRODUCT_VIDEOS", "05_BRANDING", "06_PRODUCT_DESCRIPTIONS", "07_MARKETING_AND_SEO", "08_CUSTOMER_SUPPORT", "09_LEGAL_DRAFTS", "11_MARKET_RESEARCH", "17_EXCEL_COMPATIBILITY_TESTS"]
RUNTIME = {"xlsxwriter", "openpyxl", "reportlab", "pillow", "cairosvg", "fonttools"}
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "build", ".pytest_cache", ".ruff_cache", ".hypothesis", ".mypy_cache")
# Known and accepted: Pillow ImageMath crash (CVE-2026-137940). No fixed release on PyPI on 2026-12-22; ImageMath is not used (see 19_SECURITY_AUDIT)
ACCEPTED = ["GHSA-rr9w-vmjp-9cg9"]


class BuildError(SystemExit):
    def __init__(self, text):
        super().__init__(f"BUILD STOPPED: {text}")


def run(args, cwd=None, env=None, log=None, check=True, isolated=False):
    """Run one command; the output goes to build/qa/<log> with private paths removed."""
    cmd = [str(a) for a in args]
    if isolated:
        cmd.insert(1, "-I")
    print("  $", " ".join(os.path.relpath(a, REPO) if a.startswith(str(REPO)) else a for a in cmd)[:200], flush=True)
    res = subprocess.run(cmd, cwd=cwd, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **(env or {})}, capture_output=True, text=True)  # nosec B603
    text = (res.stdout + res.stderr).replace(str(REPO), ".")
    if log:
        QA.mkdir(parents=True, exist_ok=True)
        (QA / log).write_text(text, encoding="utf-8")
    if check and res.returncode:
        print(text[-5000:])
        raise BuildError(f"exit code {res.returncode}" + (f", full output in build/qa/{log}" if log else ""))
    return res


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def fingerprint():
    """Hash over all product sources (without tests): the same sources always give the same value."""
    h = hashlib.sha256()
    for p in sorted(SRC.rglob("*")):
        rel = p.relative_to(SRC).as_posix()
        if p.is_file() and not rel.startswith("tests/") and "__pycache__" not in rel and not rel.startswith("build/") and not rel.endswith(".pyc"):
            h.update(rel.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True).stdout.strip()  # nosec


def fresh(*folders):
    for f in folders:
        shutil.rmtree(ROOT / f, ignore_errors=True)
        (ROOT / f).mkdir(parents=True)


# ---------------------------------------------------------------- steps
def prerequisites(_a):
    if sys.version_info < (3, 13):  # noqa: UP036 - older versions get a readable message instead of a syntax error
        raise BuildError("Python 3.13 or newer is required")
    missing = [t for t in ("node", "soffice", "pdftoppm", "pdftotext", "ffmpeg", "git") if not shutil.which(t)]
    if missing:
        raise BuildError(f"missing programs: {', '.join(missing)}")
    if int(run(["node", "--version"]).stdout.strip().lstrip("v").split(".")[0]) < 22:
        raise BuildError("Node 22 or newer is required")
    toml = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    if f'version = "{PR.VERSION}"' not in toml:
        raise BuildError("version in pyproject.toml differs from generator/config.py")


def dependencies(_a):
    """Installed versions must match requirements.txt; writes the software bill of materials."""
    parts, wrong = [], []
    for line in (REPO / "13_BUILD_SYSTEM" / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, wanted = line.split("==")
        try:
            have, meta = md.version(name), md.metadata(name)
        except md.PackageNotFoundError:
            wrong.append(f"{name} is missing")
            continue
        if have.split(".post")[0] != wanted:
            wrong.append(f"{name} {have} instead of {wanted}")
        licence = meta.get("License-Expression") or (meta.get("License") or "").splitlines()[:1] or [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License")][:1] or ["see package"]
        parts.append({"type": "library", "name": name, "version": have, "purl": f"pkg:pypi/{name.lower()}@{have}", "licenses": [{"license": {"name": licence if isinstance(licence, str) else licence[0][:80]}}],
                      "scope": "required" if name in RUNTIME else "optional"})
    if wrong:
        raise BuildError("dependencies differ from requirements.txt: " + "; ".join(wrong))
    note = "Build and test dependencies only. Customer files contain no third-party code."
    own = [{"type": "file", "name": p.name, "hashes": [{"alg": "SHA-256", "content": sha(p)}]} for p in sorted((SRC / "engine").glob("*.js"))]
    sbom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": "optivance-business-control-pro", "version": PR.VERSION}, "properties": [{"name": "note", "value": note}]}, "components": parts + own}
    QA.mkdir(parents=True, exist_ok=True)
    (QA / "sbom.cdx.json").write_text(json.dumps(sbom, indent=1) + "\n", encoding="utf-8")


def workbooks(_a):
    fresh("out_xlsx")
    run([PY, COPY / "generator" / "release_build.py", XLSX, "--industries"], log="release_build.log", isolated=True)
    import openpyxl
    meta = {}
    for tier in PR.TIERS:
        for lang in ("de", "en"):
            wb = openpyxl.load_workbook(XLSX / f"bcp_{tier}_{lang}_demo.xlsx", data_only=True)
            meta[f"{tier}_{lang}"] = [[ws.title, str(ws["A1"].value or ws.title), str(ws["A2"].value or "")] for ws in wb]
    fresh("docs_src")
    (ROOT / "docs_src" / "sheets.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def assistant(_a):
    fresh("assistant")
    run([PY, COPY / "engine" / "build_assistant.py", ROOT / "assistant"])


def verify(_a):
    res = run([PY, COPY / "generator" / "verify_release.py", XLSX, ROOT / "tmp_recalc"], log="verify_release.log")
    print("   ", res.stdout.strip().splitlines()[-1])


def tests(a):
    t, env = SRC / "tests", {"BCP_XLSX": str(XLSX), "BCP_ASSISTANT": str(ROOT / "assistant")}
    res = run(["node", "--test", "engine.test.js"], cwd=t, log="node_unit_tests.txt")
    print("   ", " ".join(re.findall(r"# (pass \d+|fail \d+)", res.stdout)))
    res = run([PY, "-m", "pytest", "--ignore=test_consistency.py"], cwd=t, env=env, log="pytest.txt")
    print("   ", res.stdout.strip().splitlines()[-1])
    if not a.skip_regression:
        res = run([PY, COPY / "generator" / "tests_run.py", "--out", QA / "regression.json"], log="regression.log")
        print("   ", res.stdout.strip().splitlines()[-1])
        if json.loads((QA / "regression.json").read_text(encoding="utf-8"))["summary"]["fail"]:
            raise BuildError("regression suite has failures, see build/qa/regression.log")


def security(_a):
    code = [SRC / d for d in ("generator", "engine", "assets")] + [REPO / "13_BUILD_SYSTEM"]
    req, summary, stop = REPO / "13_BUILD_SYSTEM" / "requirements.txt", {}, []
    checks = {"ruff": [PY, "-m", "ruff", "check", "--no-cache", "."], "mypy": [PY, "-m", "mypy"], "bandit": [PY, "-m", "bandit", "-q", "-ll", "-r", *code],
              "pip_audit": [PY, "-m", "pip_audit", "-r", req, *(x for v in ACCEPTED for x in ("--ignore-vuln", v))],
              "semgrep": ["semgrep", "scan", "--metrics", "off", "--error", "--config", "p/python", "--config", "p/javascript", "--exclude", "V4_V5_archiv", "--exclude", "tests", SRC, REPO / "13_BUILD_SYSTEM"],
              "gitleaks": ["gitleaks", "dir", ".", "--no-banner", "--redact"], "osv_scanner": ["osv-scanner", "scan", "source", "-L", f"requirements.txt:{req}"]}
    for name, cmd in checks.items():
        if not str(cmd[0]).startswith("/") and not shutil.which(cmd[0]):
            summary[name] = "not available on this machine"
            continue
        code_ = run(cmd, cwd=REPO, log=f"{name}.txt", check=False).returncode
        summary[name] = "ok" if code_ == 0 else f"findings (exit {code_})"
        if code_ and name != "osv_scanner":
            stop.append(name)
    if summary["osv_scanner"].startswith("findings"):
        found = set(re.findall(r"osv\.dev/([\w-]+)", (QA / "osv_scanner.txt").read_text(encoding="utf-8")))
        summary["osv_scanner"] = "only accepted: " + ", ".join(sorted(found)) if found and found <= set(ACCEPTED) else "findings"
        if not found or found - set(ACCEPTED):
            stop.append("osv_scanner")
    summary["accepted_advisories"] = ACCEPTED
    (QA / "security_summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print("   ", summary)
    if stop:
        raise BuildError("security or code findings: " + ", ".join(stop))


def images(_a):
    fresh("payhip_images", "brand")
    run([PY, COPY / "assets" / "branding.py", ROOT / "brand"], log="branding.log", isolated=True)
    res = run([PY, COPY / "assets" / "shots.py", XLSX, ROOT / "payhip_images", ROOT / "assistant"], log="shots.log", isolated=True)
    if "problems: none" not in res.stdout:
        raise BuildError("product images incomplete, see build/qa/shots.log")
    shutil.rmtree(ROOT / "payhip_images" / "_pdf", ignore_errors=True)


def docs(_a):
    fresh("master", "manuals")
    run([PY, COPY / "assets" / "manuals.py", ROOT / "docs_src" / "sheets.json", ROOT / "brand", ROOT / "manuals", XLSX, ROOT / "payhip_images"], log="manuals.log", isolated=True)
    run([PY, COPY / "assets" / "docs_gen.py", ROOT / "payhip_images", ROOT / "master", XLSX], log="docs_gen.log", isolated=True)


def videos(_a):
    fresh("videos")
    run([PY, COPY / "assets" / "videos.py", ROOT / "payhip_images", ROOT / "videos", XLSX, ROOT / "assistant"], log="videos.log", isolated=True)


def packages(_a):
    """The master ZIP also carries the reports of the repository. ZIPs are unpacked and compared with their checksums inside package.py."""
    fresh("release")
    for folder in REPORTS:
        shutil.copytree(REPO / folder, ROOT / "master" / folder, ignore=IGNORE, dirs_exist_ok=True)
    print(run([PY, COPY / "assets" / "package.py", ROOT], log="package.log", isolated=True).stdout.rstrip())


def split(path, folder):
    """Write a file above the git size limit as numbered parts with instructions."""
    parts = []
    with open(path, "rb") as fh:
        while block := fh.read(PART):
            parts.append(f"{path.name}.part{len(parts) + 1:02d}")
            (folder / parts[-1]).write_bytes(block)
    (folder / "ZUSAMMENSETZEN.md").write_text(
        f"# {path.name} zusammensetzen / reassemble\n\nDie Datei ist zu groß für Git und liegt in {len(parts)} Teilen vor. / The file is too large for git and comes in {len(parts)} parts.\n\n"
        f"- Linux, macOS: `cat {path.name}.part* > {path.name}`\n- Windows (cmd): `copy /b {'+'.join(parts)} {path.name}`\n\nSHA-256: `{sha(path)}`\n\n"
        f"Prüfen / verify: `sha256sum {path.name}` (Linux), `certutil -hashfile {path.name} SHA256` (Windows)\n", encoding="utf-8")
    return parts


def publish(a):
    """Copy the results into the numbered folders of the repository and write checksums and the release manifest."""
    old = REPO / "01_PAYHIP_CUSTOMER_PACKAGES"
    for z in old.glob("*.zip"):
        number = re.search(r"_V(\d+)\.zip$", z.name)
        if number and z.name not in PR.ZIPS.values():
            (old / f"V{number[1]}_archiv").mkdir(exist_ok=True)
            z.replace(old / f"V{number[1]}_archiv" / z.name)
    for folder in GENERATED:
        if folder != "01_PAYHIP_CUSTOMER_PACKAGES":
            shutil.rmtree(REPO / folder, ignore_errors=True)
        shutil.copytree(ROOT / "master" / folder, REPO / folder, dirs_exist_ok=True)
    for f in ("00_EXECUTIVE_SUMMARY/README_START_HERE.md", "15_RELEASE_CHECKLIST/RELEASE_CHECKLIST.md"):
        shutil.copyfile(ROOT / "master" / f, REPO / f)
    out = REPO / "22_RELEASE_MANIFEST"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    entries = []
    for z in sorted((ROOT / "release").glob("*.zip")):
        entry = {"file": z.name, "bytes": z.stat().st_size, "sha256": sha(z)}
        if z.name == PR.MASTER:
            if z.stat().st_size < GIT_LIMIT:
                shutil.copyfile(z, out / z.name)
                entry["path"] = f"22_RELEASE_MANIFEST/{z.name}"
            else:
                entry["parts"] = [{"path": f"22_RELEASE_MANIFEST/{p}", "sha256": sha(out / p)} for p in split(z, out)]
        else:
            entry["path"] = f"01_PAYHIP_CUSTOMER_PACKAGES/{z.name}"
        entries.append(entry)
    q = REPO / "10_QUALITY_ASSURANCE" / "v6"
    shutil.rmtree(q, ignore_errors=True)
    shutil.copytree(QA, q)
    shutil.copyfile(QA / "sbom.cdx.json", REPO / "19_SECURITY_AUDIT" / "sbom.cdx.json")
    dirty = [line[3:] for line in git("status", "--porcelain", "--", "12_SOURCE_CODE", "13_BUILD_SYSTEM").splitlines()]
    manifest = {"product": PR.PRODUCT, "version": PR.VERSION, "source_commit": git("rev-parse", "HEAD"), "source_commit_time": git("show", "-s", "--format=%cI", "HEAD"), "source_changed_after_commit": dirty,
                "source_fingerprint": fingerprint(), "regression_suite": "skipped" if a.skip_regression else "run",
                "tools": {"python": sys.version.split()[0], "node": run(["node", "--version"]).stdout.strip(), "libreoffice": run(["soffice", "--version"]).stdout.strip()},
                "workbooks": {p.name: sha(p) for p in sorted(XLSX.glob("*.xlsx"))}, "assistant": {p.name: sha(p) for p in sorted((ROOT / "assistant").glob("*.html"))}, "artifacts": entries}
    (out / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")


def checksums(_a):
    listed = git("ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    files = sorted(f for f in set(listed) if f != "SHA256SUMS.txt" and (REPO / f).is_file())
    (REPO / "SHA256SUMS.txt").write_text("".join(f"{sha(REPO / f)}  {f}\n" for f in files), encoding="utf-8")
    print("   ", len(files), "files")


def validate(_a):
    res = run([PY, "-m", "pytest", "test_consistency.py"], cwd=SRC / "tests", env={"BCP_PUBLISHED": "1"}, log="consistency.txt")
    print("   ", res.stdout.strip().splitlines()[-1])


STEPS = {"prerequisites": prerequisites, "dependencies": dependencies, "workbooks": workbooks, "assistant": assistant, "verify": verify, "tests": tests, "security": security,
         "images": images, "docs": docs, "videos": videos, "packages": packages, "publish": publish, "validate": validate, "checksums": checksums}
PRODUCING = ("workbooks", "assistant", "verify", "images", "docs", "videos")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="start", choices=STEPS)
    ap.add_argument("--only", choices=STEPS)
    ap.add_argument("--until", choices=STEPS)
    ap.add_argument("--skip-regression", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    names = list(STEPS)
    if a.list:
        print("\n".join(f"{i:2}. {n}" for i, n in enumerate(names, 1)))
        return
    todo = [a.only] if a.only else names[names.index(a.start) if a.start else 0:names.index(a.until) + 1 if a.until else None]
    ROOT.mkdir(exist_ok=True)
    shutil.rmtree(COPY, ignore_errors=True)
    shutil.copytree(SRC, COPY, ignore=IGNORE)
    shutil.copytree(REPO / "18_PERFORMANCE_BENCHMARKS", ROOT / "18_PERFORMANCE_BENCHMARKS", ignore=IGNORE, dirs_exist_ok=True)   # the manual quotes measured values
    state_file, mark = ROOT / "state.json", fingerprint()
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    for name in todo:
        if name in ("packages", "publish"):
            stale = [s for s in PRODUCING if state.get(s, {}).get("sources") != mark]
            if stale:
                raise BuildError(f"these steps were made from other sources, run them again: {', '.join(stale)}")
        print(f"[{names.index(name) + 1}/{len(names)}] {name}", flush=True)
        began = time.time()
        STEPS[name](a)
        state[name] = {"sources": mark, "seconds": round(time.time() - began, 1)}
        state_file.write_text(json.dumps(state, indent=1), encoding="utf-8")
        QA.mkdir(exist_ok=True)
        (QA / "build_summary.json").write_text(json.dumps({"version": PR.VERSION, "sources": mark, "steps": {k: "ok" for k in names if state.get(k, {}).get("sources") == mark}}, indent=1) + "\n", encoding="utf-8")
        print(f"    ok, {state[name]['seconds']} s", flush=True)
    print("BUILD OK")


if __name__ == "__main__":
    main()
