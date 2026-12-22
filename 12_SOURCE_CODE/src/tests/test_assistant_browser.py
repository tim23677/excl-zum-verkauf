"""Browser test of the built Import Assistant in headless Chromium: CSP, no network, rendering, XSS, downloads."""
import io
import sys
import zipfile
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import build_assistant  # noqa: E402
expect = sync_api.expect

CSV = ("Buchungstag;Betrag;Buchungstext;Verwendungszweck\r\n"
       "02.03.2026;1.190,00;Kunde Muster GmbH;RE-1001\r\n"
       "03.03.2026;-850,00;Miete Buero;Maerz\r\n"
       "03.03.2026;-850,00;Miete Buero;Maerz\r\n"
       "04.03.2026;-12,50;<img src=x onerror=window.__xss=1>;=HYPERLINK(\"x\")\r\n"
       "99.99.2026;abc;kaputt;kaputt\r\n")
BIG_ROWS = 100_000


@pytest.fixture(scope="module", params=["chromium", "firefox", "webkit"])
def browser(request):
    """Chromium, Firefox and WebKit (the engine of Safari). These are Playwright builds, not the installed Edge or Safari apps."""
    with sync_api.sync_playwright() as p:
        b = getattr(p, request.param).launch()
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


# ------------------------------------------------------------------ V6 workflow

def download_text(page, selector):
    with page.expect_download() as dl:
        page.click(selector)
    return Path(dl.value.path()).read_text(encoding="utf-8-sig")


def test_engine_runs_in_a_worker(browser, files):
    ctx, page, log = open_page(browser, files["de"])
    workers = []
    page.on("worker", lambda w: workers.append(w.url))
    process(page, files["dir"] / "bank.csv")
    assert workers and workers[0].startswith("blob:")
    assert log == {"console": [], "net": [], "errors": []}
    ctx.close()


def test_duplicates_excluded_until_approved(browser, files):
    ctx, page, log = open_page(browser, files["de"])
    process(page, files["dir"] / "bank.csv")
    assert not page.is_checked("#incdup")
    assert download_text(page, "#dltsv").count("Miete Buero") == 1
    page.select_option("#filter", "dup")
    page.click("#approveall")
    expect(page.locator("#kpis b").nth(4)).to_have_text("0")
    assert download_text(page, "#dltsv").count("Miete Buero") == 2
    assert log["errors"] == []
    ctx.close()


def test_manual_correction_and_change_log(browser, files):
    ctx, page, log = open_page(browser, files["de"])
    process(page, files["dir"] / "bank.csv")
    page.select_option("#filter", "error")
    page.click("#tbody button")
    page.fill("#fixdate", "2026-03-05")
    page.fill("#fixamount", "-7,30")
    page.click("#fixapply")
    expect(page.locator("#kpis b").nth(3)).to_have_text("0")
    with page.expect_download() as dl:
        page.click("#xlsx")
    with zipfile.ZipFile(dl.value.path()) as z:
        assert "Änderungen" in z.read("xl/workbook.xml").decode()
        assert "corrected" in z.read("xl/worksheets/sheet3.xml").decode()
    assert log["errors"] == []
    ctx.close()


def test_register_blocks_reimport(browser, files):
    ctx, page, log = open_page(browser, files["de"])
    process(page, files["dir"] / "bank.csv")
    with page.expect_download() as dl:
        page.click("#savereg")
    reg = files["dir"] / "register.json"
    reg.write_bytes(Path(dl.value.path()).read_bytes())
    ctx.close()
    ctx, page, log = open_page(browser, files["de"])
    page.set_input_files("#register", str(reg))
    expect(page.locator("#msg")).to_contain_text("Geladen")
    process(page, files["dir"] / "bank.csv")
    assert kpis(page)[4] == "4"
    assert "bereits" in page.inner_text("#tbody")
    assert log["errors"] == []
    ctx.close()


def test_multiple_files_dedup_and_broken_file_aborts_all(browser, files):
    d = files["dir"]
    (d / "a.csv").write_text("Datum;Betrag;Name\n01.03.2026;-5,00;X\n", encoding="utf-8")
    (d / "b.csv").write_text("Datum;Betrag;Name\n01.03.2026;-5,00;X\n02.03.2026;-6,00;Y\n", encoding="utf-8")
    (d / "broken.csv").write_text('Datum;Betrag;Name\n01.03.2026;-5,00;"X\n', encoding="utf-8")
    ctx, page, log = open_page(browser, files["de"])
    page.set_input_files("#file", [str(d / "a.csv"), str(d / "b.csv")])
    page.click("#run:not([disabled])")
    page.wait_for_selector("#out:not(.hide)")
    assert kpis(page)[0] == "3" and kpis(page)[4] == "1"
    page.set_input_files("#file", [str(d / "a.csv"), str(d / "broken.csv")])
    page.click("#run:not([disabled])")
    expect(page.locator("#msg")).to_contain_text("Zeile 2")
    assert page.is_hidden("#out")
    page.check("#recover")
    page.click("#run")
    page.wait_for_selector("#out:not(.hide)")
    assert kpis(page)[3] == "1"
    assert log["errors"] == []
    ctx.close()


def test_reconciliation_and_fx(browser, files):
    d = files["dir"]
    (d / "fx.csv").write_text("Datum;Betrag;Name\n01.03.2026;100 USD;X\n02.03.2026;-10,00;Y\n", encoding="utf-8")
    ctx, page, _ = open_page(browser, files["de"])
    page.fill("#fx", "USD=0,90")
    process(page, d / "fx.csv")
    page.fill("#open", "1000,00")
    page.fill("#close", "1080,00")
    assert page.inner_text("#recon") == "Saldo stimmt"
    page.fill("#close", "1081,00")
    assert "Differenz" in page.inner_text("#recon")
    ctx.close()


def test_cancel_discards_the_run(browser, files):
    ctx, page, log = open_page(browser, files["de"])
    page.set_input_files("#file", str(files["dir"] / "big.csv"))
    page.wait_for_selector("#run:not([disabled])")
    page.evaluate("() => { document.querySelector('#run').click(); return new Promise(r => setTimeout(() => { document.querySelector('#cancel').click(); r(); }, 0)); }")
    expect(page.locator("#msg")).to_contain_text("Abgebrochen")
    assert page.is_hidden("#out") and page.is_enabled("#run")
    assert log["errors"] == []
    ctx.close()


def write(files, name, text):
    p = files["dir"] / name
    p.write_text(text, encoding="utf-8")
    return p


def test_saved_register_applies_to_the_next_load(browser, files):
    ctx, page, _ = open_page(browser, files["de"])
    f = write(files, "reg1.csv", "Datum;Betrag;Text\n01.02.2026;-5,00;Kaffee\n")
    process(page, f)
    download_text(page, "#savereg")
    process(page, f)
    expect(page.locator("#tbody")).to_contain_text("bereits früher importiert")
    ctx.close()


def test_mapping_is_located_per_file(browser, files):
    """A profile with a manual mapping survives loading a file and copes with a different preamble length."""
    ctx, page, _ = open_page(browser, files["de"])
    prof = write(files, "prof.json", '{"format":"optivance-profile","version":1,"values":{},'
                 '"mapping":{"row":1,"head":["tag","wert"],"map":{"date":0,"amount":1}}}')
    page.set_input_files("#profile", str(prof))
    expect(page.locator("#msg")).to_contain_text("Geladen")
    process(page, write(files, "p.csv", "Tag;Wert\n01.02.2026;-1,00\n02.02.2026;-2,00\n"))
    expect(page.locator("#kpis b").first).to_have_text("2")
    ctx.close()


def test_correction_rejects_unreadable_amount_visibly(browser, files):
    ctx, page, _ = open_page(browser, files["de"])
    process(page, write(files, "fix.csv", "Datum;Betrag;Text\n01.02.2026;-5,00;Kaffee\n"))
    page.click("#tbody td button")
    assert "EUR" in page.inner_text("label[for=fixamount]")
    page.fill("#fixamount", "6.50")
    page.click("#fixapply")
    expect(page.locator("#fix")).to_be_visible()
    expect(page.locator("#msg")).to_contain_text("Betrag")
    ctx.close()
