"""Consistency of version, features, documents, packages and published files. Checks of published files need BCP_PUBLISHED=1 (set by the build)."""
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SRC, REPO = HERE.parent, HERE.parents[2]
sys.path[:0] = [str(SRC), str(SRC / "generator"), str(SRC / "assets"), str(SRC / "engine")]
import build_assistant as BA  # noqa: E402
import manual_text as T  # noqa: E402
import package as PK  # noqa: E402

import build as B  # noqa: E402 - needs the path above
import fw  # noqa: E402
import product as PR  # noqa: E402

published = pytest.mark.skipif(not os.environ.get("BCP_PUBLISHED"), reason="only after the build step publish")
# places where older version numbers belong: history, archive, comparison
HISTORY = re.compile(r"archiv|IST_ANALYSE|SOLL_IST|14_CHANGELOG|CHANGED_FILES|18_PERFORMANCE|FINAL_REPORT|/tests/|fixtures|SHA256SUMS|10_QUALITY_ASSURANCE/(?!v6)|21_USER|23_HIGH|comparable_products|SECURITY_AUDIT_FINAL|IMPROVEMENT_LOG|ARCHITECTURE|build\.py|24_DEV_TOOLS|README\.md$")
TEXT = {".md", ".csv", ".json", ".srt", ".html", ".svg", ".toml", ".yml", ".txt"}


def repo_files():
    for p in REPO.rglob("*"):
        rel = p.relative_to(REPO).as_posix()
        if p.is_file() and not rel.startswith(("build/", ".git/")) and not {"__pycache__", "node_modules", ".venv", ".stryker-tmp"} & set(rel.split("/")):
            yield p, rel


# ---------------------------------------------------------------- sources
def test_version_is_defined_once():
    assert f'version = "{PR.VERSION}"' in (REPO / "pyproject.toml").read_text(encoding="utf-8")
    hits = [rel for p, rel in repo_files() if p.suffix in {".py", ".js"} and "/tests/" not in rel and "archiv" not in rel and re.search(rf"[\"']{re.escape(PR.VERSION)}[\"']", p.read_text(encoding="utf-8"))]
    assert hits == ["12_SOURCE_CODE/src/generator/config.py"], hits


def test_feature_matrix_matches_the_workbooks():
    replaced = {"bbud": "bud"}                                       # the simple budget of Basic is replaced by the monthly one
    for tier in PR.TIERS:
        level = PR.TIERS.index(tier)
        promised = {s for a in PR.MATRIX["areas"] for f in a["features"] if PR.TIERS.index(f["from"]) <= level for s in f["sheets"]}
        promised = {s for s in promised if not (s in replaced and replaced[s] in B.ORDER[tier])}
        assert promised == set(B.ORDER[tier]), (tier, promised ^ set(B.ORDER[tier]))


def test_every_edition_contains_the_smaller_one():
    for small, large in zip(PR.TIERS, PR.TIERS[1:], strict=False):
        assert set(B.ORDER[small]) - {"bbud"} <= set(B.ORDER[large])


def test_manual_text_is_complete_and_names_only_existing_sheets():
    names = {lang: {v[i] for v in fw.SHEETS.values()} for i, lang in enumerate(("de", "en"))}
    known_other = {"de": {"Steuersätze", "Bezahlt am", "Brutto lt. Beleg", "Prüfung", "Bitte entscheiden"}, "en": {"Tax rates", "Paid on", "Gross per document", "Check", "Please decide"}}
    for _tier, _de, _en, blocks in T.CHAPTERS:
        for kind, low, de, en in blocks:
            assert low in PR.TIERS
            if kind not in ("hook", "shot"):
                assert de and en, (de, en)
                for lang, quoted in (("de", re.findall(r"Blatt „([^“]+)“", de)), ("en", re.findall(r"[Ss]heet “([^”]+)”", en))):
                    assert set(quoted) <= names[lang] | known_other[lang], (lang, set(quoted) - names[lang])


def test_nothing_is_called_ai_or_certified():
    bad = re.compile(r"KI-gest|AI-powered|powered by AI|GoBD-konforme|steuerlich geprüfte|bestseller|100 ?% sicher|garantiert", re.IGNORECASE)
    for p, rel in repo_files():
        if p.suffix in TEXT and rel.startswith(("02_", "06_", "07_", "08_")):
            assert not bad.search(p.read_text(encoding="utf-8")), rel


def test_imagemath_is_not_used():
    """The accepted Pillow advisory CVE-2026-137940 concerns ImageMath only."""
    for p in SRC.rglob("*.py"):
        assert p == Path(__file__) or "ImageMath" not in p.read_text(encoding="utf-8"), p


def test_assistant_is_deterministic_and_self_contained(tmp_path):
    a, b = BA.build(str(tmp_path / "a")), BA.build(str(tmp_path / "b"))
    assert [p.read_bytes() for p in a] == [p.read_bytes() for p in b]
    for p in a:
        html = p.read_text(encoding="utf-8")
        links = set(re.findall(r"https?://[\w./-]+", html))
        assert all(x.startswith(("http://schemas.openxmlformats.org", "http://schemas.microsoft.com", "http://www.w3.org")) for x in links), links
        assert not re.search(r"<(link|img|iframe|script src)", html)


# ---------------------------------------------------------------- published files
@published
def test_no_stale_version_in_published_texts():
    stale, wrong = re.compile(r"\bV[45]\b|_V[45]\.zip|\b[45]\.0\.0\b"), []
    allowed = re.compile(r"(aus|von|from|From|Von) V5\b|V5[^\n]{0,60}(V6|nach|to)|aus V4 und älter|from V4 and older|V5 and smaller|V5 und kleineren|V5 oder in|V5 or (in)?to")
    for p, rel in repo_files():
        if p.suffix in TEXT and not HISTORY.search(rel):
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                if len(line) < 5000 and stale.search(line) and not allowed.search(line):
                    wrong.append((rel, line.strip()[:120]))
    assert not wrong, wrong[:10]


@published
def test_payhip_folders_are_true():
    for tier in PR.TIERS:
        assert PK.check_seller_folder(str(REPO / "02_PAYHIP_UPLOAD_READY" / "payhip_ready" / tier)) > 10


@published
def test_customer_packages_contain_exactly_what_is_promised():
    for tier in PR.TIERS:
        path = REPO / "01_PAYHIP_CUSTOMER_PACKAGES" / PR.ZIPS[tier]
        assert PK.verify(str(path)) > 6
        with zipfile.ZipFile(path) as z:
            names = [n.split("/", 1)[1] for n in z.namelist()]
        for folder, lang in (("Deutsch", "de"), ("English", "en")):
            mine = [n for n in names if n.startswith(folder)]
            assert sum(n.endswith(".xlsx") for n in mine) == (2 if tier == "lite" else 7)
            assert f"{folder}/quickstart_{lang}.pdf" in mine
            assert (f"{folder}/manual_{tier}_{lang}.pdf" in mine) == (tier != "lite")
            assert (f"{folder}/{PR.ASSISTANT[lang]}" in mine) == (tier in ("pro", "ultimate"))
            assert (f"{folder}/{BA.TOOLS[lang]}" in mine) == (tier in ("lite", "basic"))
        assert not [n for n in names if PK.FORBIDDEN.search(n)]


@published
def test_manifest_matches_the_files():
    folder = REPO / "22_RELEASE_MANIFEST"
    m = json.loads((folder / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    assert m["version"] == PR.VERSION and re.fullmatch(r"[0-9a-f]{40}", m["source_commit"])
    assert {a["file"] for a in m["artifacts"]} == {*PR.ZIPS.values(), PR.MASTER}
    for a in m["artifacts"]:
        h = hashlib.sha256()
        for part in a.get("parts") or [{"path": a["path"]}]:
            data = (REPO / part["path"]).read_bytes()
            assert "sha256" not in part or hashlib.sha256(data).hexdigest() == part["sha256"]
            h.update(data)
        assert h.hexdigest() == a["sha256"], a["file"]


def build_script():
    spec = importlib.util.spec_from_file_location("release_script", REPO / "13_BUILD_SYSTEM" / "build.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


def test_fingerprint_covers_everything_that_decides_about_the_release():
    files = build_script().relevant_files()
    needed = ("12_SOURCE_CODE/src/engine/parse.js", "12_SOURCE_CODE/src/generator/core.py", "12_SOURCE_CODE/src/assets/shots.py", "12_SOURCE_CODE/src/features.json", "12_SOURCE_CODE/src/seller_config.json",
              "12_SOURCE_CODE/src/tests/reference_import.py", "13_BUILD_SYSTEM/build.py", "13_BUILD_SYSTEM/requirements.lock", "18_PERFORMANCE_BENCHMARKS/results_v6.jsonl", "24_DEV_TOOLS/run.py", "24_DEV_TOOLS/package-lock.json",
              "24_DEV_TOOLS/setup.sh", ".github/workflows/ci.yml", ".github/workflows/release.yml", ".claude/settings.json", "pyproject.toml", "20_ARCHITECTURE_DOCUMENTATION/IMPORT_ENGINE_SPEC.md")
    assert not set(needed) - set(files)
    assert not [f for f in files if "node_modules" in f or "__pycache__" in f or ".venv" in f]
    code = {p.relative_to(REPO).as_posix() for p in SRC.rglob("*") if p.suffix in {".py", ".js", ".json", ".css", ".html"} and not {"__pycache__", ".hypothesis", ".pytest_cache", "reports"} & set(p.parts)}
    assert not code - set(files), sorted(code - set(files))[:5]


def test_fingerprint_reacts_to_content_name_and_new_files(tmp_path):
    script = build_script()
    script.REPO, script.SRC = tmp_path, tmp_path / "12_SOURCE_CODE" / "src"
    script.git("init", "-q")
    folder = tmp_path / "24_DEV_TOOLS"
    folder.mkdir()
    seen = []
    for name, text in (("a.py", "1"), ("a.py", "2"), ("b.py", ""), ("a.py", "2b.py")):      # changed, added, content moved between two files
        (folder / name).write_text(text, encoding="utf-8")
        seen.append(script.fingerprint())
    (folder / "b.py").rename(folder / "c.py")
    seen.append(script.fingerprint())
    assert len(set(seen)) == len(seen)
    (folder / "README.md").write_text("report", encoding="utf-8")
    assert script.fingerprint() == seen[-1]
    # everything that is copied from the sources counts, also with odd names, in folders called bin or reports, and when git ignores it
    (script.SRC / "assets" / "reports").mkdir(parents=True)
    (tmp_path / ".git" / "info" / "exclude").write_text("hidden.py\n", encoding="utf-8")
    for name in ('a"b.py', "tab\there.py", "reports/x.py", "hidden.py"):
        (script.SRC / "assets" / name).write_text(name, encoding="utf-8")
        seen.append(script.fingerprint())
    assert len(set(seen)) == len(seen)
    (script.SRC / "link").symlink_to(tmp_path)
    with pytest.raises(SystemExit, match="links are not allowed"):
        script.fingerprint()


def test_changed_results_in_the_build_folder_are_noticed(tmp_path):
    script = build_script()
    script.ROOT = tmp_path
    (tmp_path / "assistant").mkdir()
    page = tmp_path / "assistant" / "a.html"
    page.write_text("1", encoding="utf-8")
    before = script.digest("assistant")
    page.write_text("2", encoding="utf-8")
    assert script.digest("assistant") != before
    for folder in ("out_xlsx", "assistant", "payhip_images", "master", "videos", "release"):
        assert any(folder in folders for folders in script.OUTPUT.values())


def test_excel_check_is_only_claimed_for_the_checked_version():
    result = json.loads((REPO / "17_EXCEL_COMPATIBILITY_TESTS" / "excel_engine_results.json").read_text(encoding="utf-8"))
    for lang in ("de", "en"):
        assert (result["version"] in PR.excel_status(lang)) is (result["version"] != PR.VERSION)


@published
def test_master_package_carries_the_current_reports():
    script, folder = build_script(), REPO / "22_RELEASE_MANIFEST"
    parts = sorted(folder.glob(PR.MASTER + "*"))
    data = io.BytesIO(b"".join(p.read_bytes() for p in parts))
    with zipfile.ZipFile(data) as z:
        packed = {n.split("/", 1)[1]: n for n in z.namelist() if not n.endswith("/")}
        listed = {f for f in script.files_in_git(*script.REPORTS) if f != "19_SECURITY_AUDIT/sbom.cdx.json" and (REPO / f).is_file()}
        old = [f for f in listed if f not in packed or z.read(packed[f]) != (REPO / f).read_bytes()]
        gone = [f for f in packed if f.split("/")[0] in script.REPORTS and f not in listed and f != "19_SECURITY_AUDIT/sbom.cdx.json"]
    assert not old and not gone, ("reports changed after packing, run build.py --from packages", old[:5], gone[:5])


@published
def test_packages_were_made_from_the_current_sources():
    script = build_script()
    m = json.loads((REPO / "22_RELEASE_MANIFEST" / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    assert m["source_fingerprint"] == script.fingerprint(), "sources changed after the last release build: run 13_BUILD_SYSTEM/build.py"
    assert m["regression_suite"] == "passed"


@published
def test_customers_get_exactly_the_tested_workbooks():
    m = json.loads((REPO / "22_RELEASE_MANIFEST" / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    tested, seen = {**m["workbooks"], **m["assistant"]}, set()
    for tier in PR.TIERS:
        with zipfile.ZipFile(REPO / "01_PAYHIP_CUSTOMER_PACKAGES" / PR.ZIPS[tier]) as z:
            for n in z.namelist():
                name = n.rsplit("/", 1)[1]
                if name.endswith((".xlsx", ".html")):
                    assert hashlib.sha256(z.read(n)).hexdigest() == tested[name], n
                    seen.add(name)
    assert seen == set(tested)


@published
def test_images_and_videos_are_described():
    with (REPO / "03_PRODUCT_IMAGES" / "alt_texts.csv").open(encoding="utf-8") as fh:
        alts = {r["file"]: r["alt"] for r in csv.DictReader(fh)}
    images = {p.name for p in (REPO / "03_PRODUCT_IMAGES").glob("*.png")}
    assert images == set(alts) and all(alts.values())
    for v in (REPO / "04_PRODUCT_VIDEOS").glob("*.mp4"):
        assert v.with_suffix(".srt").exists(), v.name


@published
def test_local_links_in_markdown_exist():
    wrong = []
    for p, rel in repo_files():
        if p.suffix == ".md" and "archiv" not in rel:
            for target in re.findall(r"\]\((?!https?:|mailto:|#)([^)#\s]+)", p.read_text(encoding="utf-8")):
                if not (p.parent / target).exists():
                    wrong.append((rel, target))
    assert not wrong, wrong


def test_start_sheet_names_the_version_that_was_checked_in_excel(tmp_path):
    result = json.loads((REPO / "17_EXCEL_COMPATIBILITY_TESTS" / "excel_engine_results.json").read_text(encoding="utf-8"))
    import openpyxl
    for lang, engine in (("de", "Excel-Engine von Microsoft 365"), ("en", "Excel engine of Microsoft 365")):
        path = tmp_path / f"{lang}.xlsx"
        B.build(str(path), "lite", lang, "blank")
        text = " ".join(str(c.value) for row in openpyxl.load_workbook(path)["Start"].iter_rows() for c in row if c.value)
        assert engine in text
        assert (f"ersion {result['version']})" in text) is (result["version"] != PR.VERSION)
        assert "ohne Rechnung" not in text and "without an invoice" not in text


def test_build_notices_changed_test_results_but_accepts_its_own(tmp_path, monkeypatch):
    script = build_script()
    monkeypatch.setattr(script, "ROOT", tmp_path)
    monkeypatch.setattr(script, "QA", tmp_path / "qa")
    monkeypatch.setattr(script, "COPY", tmp_path / "src")
    monkeypatch.setattr(script, "fingerprint", lambda: "same")
    (tmp_path / "qa").mkdir()
    fail = {"packages": True}

    def step(name):
        def work(_a):
            (tmp_path / "qa" / f"{name}.txt").write_text(name, encoding="utf-8")
            if fail.pop(name, None):
                raise script.BuildError("first attempt")
            return {"regression": True, "complete": True}
        return work
    monkeypatch.setattr(script, "STEPS", {n: step(n) for n in script.STEPS})

    def build(*args):
        monkeypatch.setattr(sys, "argv", ["build.py", *args])
        script.main()
    with pytest.raises(SystemExit, match="first attempt"):
        build()
    build("--from", "packages")                    # the log of the failed step is no reason to stop
    (tmp_path / "qa" / "tests.txt").write_text("better", encoding="utf-8")
    for args in (("--from", "packages"), ("--only", "videos"), ("--from", "packages")):
        if args[1] == "videos":
            build(*args)                           # a later step does not legalise the change
        else:
            with pytest.raises(SystemExit, match="changed outside of the build"):
                build(*args)
