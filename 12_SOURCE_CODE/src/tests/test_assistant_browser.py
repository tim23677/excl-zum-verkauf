"""Browser test of the built Import Assistant in headless Chromium: CSP, no network, rendering, XSS, downloads."""
import io
import sys
import zipfile
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import build_assistant  # noqa: E402

CSV = ("Buchungstag;Betrag;Buchungstext;Verwendungszweck\r\n"
       "02.03.2026;1.190,00;Kunde Muster GmbH;RE-1001\r\n"
       "03.03.2026;-850,00;Miete Buero;Maerz\r\n"
       "03.03.2026;-850,00;Miete Buero;Maerz\r\n"
       "04.03.2026;-12,50;<img src=x onerror=window.__xss=1>;=HYPERLINK(\"x\")\r\n"
       "99.99.2026;abc;kaputt;kaputt\r\n")
BIG_ROWS = 100_000


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("assistant")
    de, en = build_assistant.build(str(d))
    (d / "bank.csv").write_bytes(CSV.encode("cp1252"))
    big = ["Buchungstag;Betrag;Buchungstext;Verwendungszweck"]
    big += [f"{1 + i % 28:02d}.03.2026;{'-' if i % 3 else ''}{i % 900 + 1},{i % 100:02d};Kunde {i % 500};RE-{i}" for i in range(BIG_ROWS)]
    (d / "big.csv").write_text("\n".join(big), encoding="utf-8")
    return {"de": de, "en": en, "dir": d}


def open_page(browser, path):
    ctx = browser.new_context(accept_downloads=True)
    page = ctx.new_page()
    log = {"console": [], "net": [], "errors": []}
    page.on("console", lambda m: log["console"].append(m.text) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: log["errors"].append(str(e)))
    page.on("request", lambda r: log["net"].append(r.url) if r.url.startswith(("http:", "https:", "ws:")) else None)
    page.goto(Path(path).as_uri())
    return ctx, page, log


def process(page, csv_path):
    page.set_input_files("#file", str(csv_path))
    page.wait_for_selector("#run:not([disabled])")
    page.click("#run")
    page.wait_for_selector("#out:not(.hide)", timeout=120_000)


def kpis(page):
    return [b.inner_text() for b in page.query_selector_all("#kpis b")]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_processes_file_offline_without_csp_errors(browser, files, lang):
    ctx, page, log = open_page(browser, files[lang])
    process(page, files["dir"] / "bank.csv")
    read, ok, review, error, dup = [int(x) for x in kpis(page)[:5]]
    assert (read, error, dup) == (5, 1, 1)
    assert ok + review + error == read
    assert page.evaluate("window.__xss") is None
    assert page.query_selector("#tbody img") is None
    assert "<img src=x" in page.inner_text("#tbody")
    assert log == {"console": [], "net": [], "errors": []}
    ctx.close()


def test_downloads(browser, files):
    ctx, page, log = open_page(browser, files["de"])
    process(page, files["dir"] / "bank.csv")
    with page.expect_download() as dl:
        page.click("#xlsx")
    data = Path(dl.value.path()).read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert "<f>" not in sheet
    with page.expect_download() as dl:
        page.click("#dltsv")
    text = Path(dl.value.path()).read_text(encoding="utf-8-sig")
    assert "kaputt" not in text
    assert "\t=HYPERLINK" not in text
    assert log["errors"] == [] and log["net"] == []
    ctx.close()


def test_language_switch(browser, files):
    ctx, page, _ = open_page(browser, files["de"])
    page.select_option("#lang", "en")
    assert page.inner_text("#run") == "Process file"
    ctx.close()


def test_100k_rows_in_browser(browser, files, record_property):
    ctx, page, log = open_page(browser, files["de"])
    process(page, files["dir"] / "big.csv")
    assert kpis(page)[0] == str(BIG_ROWS)
    shown = page.inner_text("#msg")
    record_property("message", shown)
    print("Browser:", shown)
    assert len(page.query_selector_all("#tbody tr")) == 200
    assert log["errors"] == []
    ctx.close()
