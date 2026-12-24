"""Browser tests of the built Import Assistant in headless browsers: privacy, rendering, decisions, takeover, move, backup check.

BCP_BROWSERS=chromium,firefox,webkit selects the engines (default: chromium). WebKit is the engine of Safari, but it is not Safari on a Mac.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import openpyxl
import pytest

sync_api = pytest.importorskip("playwright.sync_api")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine"))
import build_assistant  # noqa: E402 - needs the path above

XLSX = Path(os.environ.get("BCP_XLSX", HERE.parents[1] / "out_xlsx"))
CSV = ("Buchungstag;Betrag;Buchungstext;Verwendungszweck\r\n"
       "02.03.2026;1.190,00;Kunde Muster GmbH;Zahlung\r\n"
       "03.03.2026;-850,00;Miete Buero;Maerz\r\n"
       "03.03.2026;-850,00;Miete Buero;Maerz\r\n"
       "04.03.2026;-12,50;<img src=x onerror=window.__xss=1>;=HYPERLINK(\"x\")\r\n"
       "05.03.2026;$ -99,00;Hosting;Cloud\r\n"
       "99.99.2026;abc;kaputt;kaputt\r\n")


@pytest.fixture(scope="module", params=os.environ.get("BCP_BROWSERS", "chromium").split(","))
def browser(request):
    with sync_api.sync_playwright() as p:
        b = getattr(p, request.param).launch()
        yield b
        b.close()


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("assistant")
    de, en = build_assistant.build(str(d))[:2]
    (d / "bank.csv").write_bytes(CSV.encode("cp1252"))
    big = ["Buchungstag;Betrag;Buchungstext;Verwendungszweck"]
    big += [f"{1 + i % 28:02d}.03.2026;{'-' if i % 3 else ''}{i % 900 + 1},{i % 100:02d};Kunde {i % 500};RE-{i}" for i in range(400_000)]
    (d / "big.csv").write_text("\n".join(big), encoding="utf-8")
    return {"de": de, "en": en, "tools": d / build_assistant.TOOLS["de"], "dir": d}


class Page:
    def __init__(self, browser, path, **ctx):
        self.ctx = browser.new_context(accept_downloads=True, **ctx)
        self.page = self.ctx.new_page()
        self.log = []
        self.page.on("console", lambda m: self.log.append(m.text) if m.type in ("error", "warning") else None)
        self.page.on("pageerror", lambda e: self.log.append(str(e)))
        self.page.on("request", lambda r: None if r.url.startswith(("file:", "blob:")) else self.log.append(r.url))
        self.page.on("dialog", lambda d: d.accept())
        self.page.goto(Path(path).as_uri())

    def bank(self, *paths):
        self.page.set_input_files("#fileBank", [str(p) for p in paths])
        self.page.wait_for_selector("#rows tbody tr", timeout=120_000)
        self.idle()

    def book(self, path):
        self.page.set_input_files("#fileBook", str(path))
        self.page.wait_for_selector("#dropBook.set", timeout=60_000)
        self.idle()

    def idle(self):
        self.page.wait_for_timeout(300)
        self.page.wait_for_selector("#bar.hide", state="attached", timeout=120_000)
        self.page.wait_for_timeout(100)

    def until(self, condition, seconds=120):
        """Own polling: page.wait_for_function needs eval, which the page's CSP forbids."""
        end = time.time() + seconds
        while not condition():
            assert time.time() < end, "condition not met in time"
            self.page.wait_for_timeout(100)

    def kpis(self):
        """Order: read, ok, review, error, duplicate."""
        return [int(re.sub(r"\D", "", b.inner_text())) for b in self.page.query_selector_all("#kpis b")[:5]]

    def click(self, selector):
        self.page.click(selector)
        self.idle()

    def save(self, selector, target):
        with self.page.expect_download(timeout=60_000) as dl:
            self.page.click(selector)
        dl.value.save_as(target)
        self.idle()
        return dl.value.suggested_filename


@pytest.fixture
def make(browser):
    pages = []

    def _make(path, **ctx):
        pages.append(Page(browser, path, **ctx))
        return pages[-1]
    yield _make
    for p in pages:
        p.ctx.close()


def workbook(tier, lang, kind):
    hits = sorted(XLSX.glob(f"*_{tier}_{lang}_{kind}*.xlsx"))
    if not hits:
        pytest.skip(f"no built workbook for {tier} {lang} {kind} in {XLSX}")
    return hits[0]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_reads_offline_and_shows_text_only_as_text(make, files, lang):
    p = make(files[lang])
    p.bank(files["dir"] / "bank.csv")
    read, ok, review, error, dup = p.kpis()
    assert (read, error, dup) == (6, 2, 0) and ok + review + error == read
    assert p.page.evaluate("window.__xss") is None and p.page.query_selector("#rows img") is None
    assert "<img src=x" in p.page.inner_text("#rows")
    assert "{" not in p.page.inner_text("body"), "unfilled placeholder in the interface"
    assert p.log == []


def test_network_is_blocked_by_the_page_itself(make, files):
    p = make(files["de"])
    assert p.page.evaluate("fetch('https://example.com').then(() => 'open', () => 'blocked')") == "blocked"
    csp = p.page.get_attribute("meta[http-equiv=Content-Security-Policy]", "content")
    assert "default-src 'none'" in csp and "connect-src 'none'" in csp
    assert "unsafe-inline" not in csp.split("script-src")[1].split(";")[0] and "unsafe-eval" not in csp


def test_no_unsafe_dom_access_in_source():
    ui = (HERE.parent / "engine" / "ui.js").read_text(encoding="utf-8")
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function", ui)


def test_ambiguous_currency_needs_symbol_and_rate(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    assert p.kpis()[3] == 2
    p.click("#ask button")                      # $ = USD
    assert "USD" in p.page.inner_text("#ask") and p.kpis()[3] == 2, "without a rate the row must stay an error"
    p.page.fill("#ask input", "0,92")
    p.click("#ask button")
    assert p.kpis()[3] == 1
    assert "-91,08" in p.page.inner_text("#rows")


def test_edit_undo_redo_filter_and_bulk(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    first = "#rows tbody tr:first-child td.cat input"
    p.page.fill(first, "Beratung")
    p.page.press(first, "Tab")
    p.idle()
    assert p.page.input_value(first) == "Beratung"
    p.click("#undo")
    assert p.page.input_value(first) == ""
    p.click("#redo")
    assert p.page.input_value(first) == "Beratung"
    p.page.fill("#q", "miete")
    p.page.wait_for_timeout(600)
    assert len(p.page.query_selector_all("#rows tbody tr")) == 2
    p.page.check("#rows thead input")
    p.click("#bulk button:nth-of-type(2)")      # leave out
    assert p.page.inner_text("#rows tbody").count("Miete Buero") == 2
    assert len(p.page.query_selector_all("#rows tbody tr.out")) == 2


def test_takeover_into_workbook_and_repeat_import(make, files, tmp_path):
    p = make(files["de"])
    source = workbook("pro", "de", "demo")
    before = source.read_bytes()
    p.book(source)
    p.bank(files["dir"] / "bank.csv")
    assert p.page.is_disabled("#takeover"), "an open decision must block the takeover"
    p.page.select_option("#rows tbody tr:nth-child(3) td:last-child select", "0")
    p.idle()
    out = tmp_path / "neu.xlsx"
    p.save("#takeover", out)
    assert source.read_bytes() == before
    assert "stimmt überein" in p.page.inner_text("#done")
    old, new = ([r for r in openpyxl.load_workbook(f)["Bankdaten"].iter_rows(min_row=6, values_only=True) if any(r)] for f in (source, out))
    assert new[:len(old)] == old, "existing bank rows must stay as they were"
    refs = new[len(old):]
    assert len(refs) == 3 + 1, "three taken rows and the one left out, which is kept as ignored"
    texts = [str(v) for r in refs for v in r if v]
    assert not any(t.startswith("=") for t in texts), "bank text must never become a formula"
    q = make(files["de"])
    q.book(out)
    q.bank(files["dir"] / "bank.csv")
    assert q.kpis()[1] == 0
    assert q.page.inner_text("#rows").count("Bankdaten, Zeile") >= 3
    assert p.log == [] and q.log == []


def test_exports_open_and_contain_no_formulas(make, files, tmp_path):
    p = make(files["en"])
    p.bank(files["dir"] / "bank.csv")
    p.page.select_option("#rows tbody tr:nth-child(3) td:last-child select", "1")
    p.idle()
    p.save("#xXlsx", tmp_path / "a.xlsx")
    wb = openpyxl.load_workbook(tmp_path / "a.xlsx")
    assert wb.worksheets[0].max_row == 5
    assert all(c.data_type != "f" for ws in wb for row in ws for c in row)
    p.save("#xLog", tmp_path / "log.csv")
    assert "abc" in (tmp_path / "log.csv").read_text(encoding="utf-8-sig")


@pytest.mark.parametrize("tier,word", [("pro", "Alle Eingaben wurden übertragen"), ("basic", "Budgetplanung: Tabelle ohne Gegenstück")])
def test_move_to_a_larger_edition(make, files, tmp_path, tier, word):
    p = make(files["de"])
    p.page.click("#tab-move")
    p.page.set_input_files("#fileOld", str(workbook(tier, "de", "demo")))
    p.page.set_input_files("#fileNew", str(workbook("ultimate", "de", "blank")))
    p.page.wait_for_selector("#migrate:not([disabled])")
    p.save("#migrate", tmp_path / "m.xlsx")
    assert word in p.page.inner_text("#moveOut")
    p.page.click("#tab-check")
    p.page.set_input_files("#fileA", str(tmp_path / "m.xlsx"))
    p.page.wait_for_selector("#checkOut table")
    p.page.set_input_files("#fileB", str(workbook("ultimate", "de", "blank")))
    p.until(lambda: "unterscheiden" in p.page.inner_text("#checkOut"))
    assert p.log == []


@pytest.mark.parametrize("payload,word", [(b"PK\x03\x04broken", "Excel"), (b"hello", "Excel")])
def test_damaged_workbook_gives_a_plain_message(make, files, tmp_path, payload, word):
    (tmp_path / "x.xlsx").write_bytes(payload)
    p = make(files["de"])
    p.page.set_input_files("#fileBook", str(tmp_path / "x.xlsx"))
    p.page.wait_for_selector("#toast.bad")
    text = p.page.inner_text("#toast")
    assert "Unerwartet" not in text and len(text) > 20


def test_unknown_columns_can_be_mapped(make, files, tmp_path):
    (tmp_path / "x.csv").write_text("Wann;Wieviel;Wer\n01.03.2026;-5,00;Kiosk\n02.03.2026;7,00;Kunde\n", encoding="utf-8")
    p = make(files["de"])
    p.page.set_input_files("#fileBank", str(tmp_path / "x.csv"))
    p.page.wait_for_selector("#format[open]")
    maps = p.page.query_selector_all("#format .grid:nth-of-type(2) select")
    maps[0].select_option("0")
    maps[2].select_option("1")
    maps[6].select_option("2")
    p.click("#format .row button")
    assert p.kpis()[0] == 2 and "Kiosk" in p.page.inner_text("#rows")


def test_nothing_is_stored_without_consent(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    p.click("#rulesCard summary")
    p.click("#applyRules")
    assert p.page.evaluate("localStorage.length") == 0
    p.page.check("#remember")
    stored = p.page.evaluate("JSON.stringify(localStorage)")
    assert "Miete" in stored and "Muster" not in stored and "1190" not in stored and "1.190" not in stored
    p.page.click("#forget")
    assert p.page.evaluate("localStorage.length") == 0


def test_diagnostic_report_has_no_financial_data(make, files, tmp_path):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    p.save("#diag", tmp_path / "d.json")
    text = (tmp_path / "d.json").read_text(encoding="utf-8")
    assert json.loads(text)["files"][0]["rows"] == 6
    assert not re.search(r"Muster|Miete|1190|bank\.csv", text)


def test_large_file_keeps_page_responsive_and_can_be_cancelled(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    p.page.set_input_files("#fileBank", str(files["dir"] / "big.csv"))
    p.page.wait_for_selector("#bar:not(.hide)")
    start = time.time()
    p.page.evaluate("1+1")
    assert time.time() - start < 0.5, "the page must not freeze while the worker runs"
    p.page.click("#cancel")
    p.page.wait_for_selector("#toast:not(.hide)")
    p.idle()
    assert p.kpis()[0] == 6
    p.page.set_input_files("#fileBank", str(files["dir"] / "big.csv"))
    p.until(lambda: p.kpis()[0] > 6)
    assert p.kpis()[0] == 400_006
    p.until(lambda: len(p.page.query_selector_all("#rows tbody tr")) == 100)          # the table follows the figures


def test_second_click_on_cancel_does_not_repeat_steps(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "big.csv")
    p.until(lambda: p.kpis()[0] == 400_000)
    p.bank(files["dir"] / "bank.csv")
    p.until(lambda: p.kpis()[0] == 400_006)
    p.page.set_input_files("#fileBank", str(files["dir"] / "big.csv"))
    p.page.wait_for_selector("#bar:not(.hide)")
    p.page.click("#cancel")
    p.page.wait_for_timeout(300)
    if p.page.is_visible("#cancel"):
        p.page.click("#cancel")                        # while the earlier steps are being replayed
    p.idle()
    p.click("#undo") if p.page.is_enabled("#undo") else None
    p.page.fill("#q", "xyz")                           # any query asks the worker, whose state is what counts
    p.idle()
    p.page.fill("#q", "")
    p.until(lambda: "400.006" in p.page.inner_text("#page"))


def test_selection_ends_when_files_change(make, files, tmp_path):
    for name in ("alt", "neu"):
        (tmp_path / f"{name}.csv").write_text(f"Datum;Betrag;Name\n01.03.2026;-5,00;{name}1\n02.03.2026;7,00;{name}2\n", encoding="utf-8")
    p = make(files["de"])
    p.bank(tmp_path / "alt.csv", tmp_path / "neu.csv")
    for i in (1, 2):
        p.page.check(f"#rows tbody tr:nth-child({i}) td:first-child input")
    assert p.page.is_visible("#bulk")
    p.page.click("#files tbody tr:nth-child(1) button:last-child")
    p.idle()
    assert p.kpis()[0] == 2 and "neu1" in p.page.inner_text("#rows")
    assert not p.page.is_visible("#bulk") and not p.page.query_selector("#rows tbody input[type=checkbox]:checked")


def test_file_without_header_keeps_its_first_transaction(make, files, tmp_path):
    (tmp_path / "x.csv").write_text("01.03.2026;-5,00;Kiosk\n02.03.2026;7,00;Kunde\n03.03.2026;8,00;Kunde\n", encoding="utf-8")
    p = make(files["de"])
    p.page.set_input_files("#fileBank", str(tmp_path / "x.csv"))
    p.page.wait_for_selector("#format[open]")
    p.page.get_by_label("keine Kopfzeile").check()
    maps = p.page.query_selector_all("#format .grid:nth-of-type(2) select")
    for index, column in ((0, "0"), (2, "1"), (6, "2")):
        maps[index].select_option(column)
    p.click("#format .row button")
    assert p.kpis()[0] == 3 and "Kiosk" in p.page.inner_text("#rows")


def test_works_with_keyboard_and_on_a_phone(make, files):
    p = make(files["de"], viewport={"width": 390, "height": 800})
    p.bank(files["dir"] / "bank.csv")
    assert p.page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "page must not scroll sideways"
    p.page.focus("#tab-import")
    p.page.keyboard.press("ArrowRight")
    assert p.page.is_visible("#p-move") and not p.page.is_visible("#p-import")
    unnamed = p.page.evaluate("""[...document.querySelectorAll('input,select,textarea,button')].filter(e => e.offsetParent && !e.labels?.length
        && !e.getAttribute('aria-label') && !e.textContent.trim()).map(e => e.outerHTML.slice(0, 90))""")
    assert unnamed == []


def test_language_switch(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    p.page.select_option("#lang", "en")
    p.idle()
    text = p.page.inner_text("body")
    assert "Review transactions" in text and "Umsätze" not in text


def test_reduced_page_for_small_editions(make, files):
    p = make(files["tools"])
    assert not p.page.is_visible("#tab-import") and p.page.is_visible("#p-move")
    assert "Umzug und Sicherung" in p.page.title() and p.log == []


def test_keyboard_focus_stays_in_the_row_after_a_decision(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    spot = "(() => { const a = document.activeElement, t = a.closest('#rows tr'); return t ? t.dataset.id + '/' + [...t.querySelectorAll('input,select')].indexOf(a) : a.tagName; })()"
    row = p.page.query_selector_all("#rows tbody tr select[aria-label]")[1]
    row.focus()
    before = p.page.evaluate(spot)
    assert "/" in before
    row.select_option("0")
    p.idle()
    p.page.wait_for_timeout(300)
    assert p.page.evaluate(spot) == before


def test_errors_stay_visible_and_name_the_row(make, files):
    p = make(files["de"])
    p.bank(files["dir"] / "bank.csv")
    p.page.fill("#rows tbody tr:first-child input.num", "500")
    p.page.keyboard.press("Tab")
    p.page.wait_for_selector("#toast.bad")
    assert re.search(r"Zeile \d+: .*zwischen 0 und \d+ %", p.page.inner_text("#toast"))
    assert p.page.get_attribute("#rows tbody tr:first-child input.num", "aria-invalid") == "true"
    p.page.wait_for_timeout(10_000)
    assert p.page.is_visible("#toast.bad")
    p.page.click("#toast button")
    assert not p.page.is_visible("#toast")


def test_error_of_one_file_survives_the_next_file(make, files, tmp_path):
    (tmp_path / "kaputt.xml").write_text('<!DOCTYPE a [<!ENTITY x "y">]><Document><BkToCstmrStmt/></Document>', encoding="utf-8")
    p = make(files["de"])
    p.bank(tmp_path / "kaputt.xml", files["dir"] / "bank.csv")
    p.page.wait_for_selector("#toast.bad")
    assert "kaputt.xml" in p.page.inner_text("#toast")
    assert p.kpis()[0] == 6


def test_remembered_file_names_hide_account_numbers(make, files, tmp_path):
    name = "Umsaetze_DE89370400440532013000.csv"
    (tmp_path / name).write_bytes((files["dir"] / "bank.csv").read_bytes())
    p = make(files["de"])
    p.page.check("#remember")
    p.bank(tmp_path / name)
    assert "Umsaetze_DE" in p.page.evaluate("JSON.stringify(localStorage)")
    assert "0532013000" not in p.page.evaluate("JSON.stringify(localStorage)")


def test_file_list_fits_on_a_phone(make, files):
    p = make(files["de"], viewport={"width": 390, "height": 800})
    p.bank(files["dir"] / "bank.csv")
    for b in p.page.query_selector_all("#files button"):
        box = b.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 390, b.inner_text()


def test_two_files_without_header_are_asked_one_after_the_other(make, files, tmp_path):
    for n in "ab":
        (tmp_path / f"{n}.csv").write_text(f"Wann;Wieviel;Wer\n01.03.2026;-5,00;Kiosk {n}\n", encoding="utf-8")
    p = make(files["de"])
    p.page.set_input_files("#fileBank", [str(tmp_path / "a.csv"), str(tmp_path / "b.csv")])
    for n in "ab":
        p.until(lambda n=n: p.page.is_visible("#format[open]") and f"{n}.csv" in p.page.inner_text("#format h2"))
        maps = p.page.query_selector_all("#format .grid:nth-of-type(2) select")
        for at, col in ((0, "0"), (2, "1"), (6, "2")):
            maps[at].select_option(col)
        p.page.click("#format .row button")
    p.until(lambda: "Kiosk a" in p.page.inner_text("#rows") and "Kiosk b" in p.page.inner_text("#rows"))


def test_guide_shows_the_next_step(make, files):
    p = make(files["de"])
    assert "Bankdateien wählen" in p.page.inner_text("#guide")
    p.bank(files["dir"] / "bank.csv")
    text = p.page.inner_text("#guide")
    assert "Bankdateien gelesen: 1" in text and "Unlesbare Zeilen ansehen (2)" in text and "Entscheidungen treffen (1)" in text
    p.page.get_by_role("button", name="Unlesbare Zeilen ansehen (2)").click()
    p.until(lambda: len(p.page.query_selector_all("#rows tbody tr")) == 2)
    fixes = p.page.inner_text("#fixes")
    assert "Das Datum gibt es nicht" in fixes and "Tragen Sie ihn" not in fixes
    assert p.log == []


def test_mixed_and_short_dates_are_asked(make, files, tmp_path):
    (tmp_path / "m.csv").write_text("Datum;Betrag;Name\n31/01/2026;5,00;A\n01/31/2026;6,00;B\n02/03/2026;7,00;C\n", encoding="utf-8")
    (tmp_path / "y.csv").write_text("Datum;Betrag;Name\n26-12-27;5,00;A\n", encoding="utf-8")
    p = make(files["de"])
    p.bank(tmp_path / "m.csv")
    assert "verschiedene Datumsformate" in p.page.inner_text("#ask") and p.kpis()[3] == 1
    p.page.get_by_role("button", name="Monat zuerst").click()
    p.idle()
    assert "03.02.2026" in p.page.inner_text("#rows") and not p.page.inner_text("#ask")
    p = make(files["de"])
    p.bank(tmp_path / "y.csv")
    p.page.get_by_role("button", name="Jahr zuerst").click()
    p.idle()
    assert "27.12.2026" in p.page.inner_text("#rows")


def test_cut_files_are_refused_and_balances_explained(make, files, tmp_path):
    ofx = ("<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>EUR<BANKACCTFROM><ACCTID>K1</BANKACCTFROM><BANKTRANLIST><STMTTRN><DTPOSTED>20260102<TRNAMT>-500.00<FITID>1<NAME>Miete</STMTTRN>"
           "</BANKTRANLIST><LEDGERBAL><BALAMT>1200.50</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>")
    (tmp_path / "gut.ofx").write_text(ofx, encoding="utf-8")
    (tmp_path / "halb.ofx").write_text(ofx[:200], encoding="utf-8")
    p = make(files["de"])
    p.bank(tmp_path / "halb.ofx", tmp_path / "gut.ofx")
    p.page.wait_for_selector("#toast.bad")
    assert "halb.ofx" in p.page.inner_text("#toast") and "Ende fehlt" in p.page.inner_text("#toast")
    assert p.kpis()[0] == 1 and "1.200,50, nicht prüfbar" in p.page.inner_text("#files")


def test_takeover_warns_when_the_balance_differs(make, files, tmp_path):
    (tmp_path / "s.sta").write_text(":20:S\r\n:25:DE1\r\n:60F:C260101EUR0,00\r\n:61:2601020102C10,00NTRFNONREF\r\n:86:166?20Test?32Kunde\r\n:62F:C260102EUR25,00\r\n-", encoding="utf-8")
    p = make(files["de"])
    asked = []
    p.page.on("dialog", lambda d: asked.append(d.message))
    p.book(workbook("pro", "de", "demo"))
    p.bank(tmp_path / "s.sta")
    p.save("#takeover", tmp_path / "o.xlsx")
    assert "s.sta" in asked[0] and "Es können Umsätze fehlen" in asked[0]


def test_keyboard_focus_is_visible_on_every_file_field(make, files):
    p = make(files["de"])
    for field, seen in (("#fileBook", "#dropBook"), ("#fileBank", "#dropBank")):
        p.page.focus("#lang")
        for _ in range(40):
            p.page.keyboard.press("Tab")
            if p.page.evaluate("s => document.activeElement === document.querySelector(s)", field):
                break
        style = p.page.evaluate("s => { const c = getComputedStyle(document.querySelector(s)); return [c.outlineStyle, parseFloat(c.outlineWidth)] }", seen)
        assert style[0] == "solid" and style[1] >= 2, (field, style)
    assert not p.log


def test_empty_file_and_unreadable_balance_are_explained(make, files, tmp_path):
    p = make(files["de"])
    empty, mt = tmp_path / "leer.csv", tmp_path / "auszug.sta"
    empty.write_text("\n\n", encoding="utf-8")
    p.page.set_input_files("#fileBank", str(empty))
    p.until(lambda: "Die Datei ist leer" in p.page.inner_text("body"))
    mt.write_text(":20:X\n:25:DE1\n:60F:C260101EUR100,00\n:61:2601020102C5,00NTRF\n:86:Text\n:62F:C260131EUR105,00\n"
                  ":20:Y\n:25:DE2\n:60F:C260101EUR100,00\n:61:2601020102C5,00NTRF\n:86:Text\n:62F:C260131EUR105.00\n-", encoding="utf-8")
    p.bank(mt)
    text = p.page.inner_text("#files")
    assert "nicht lesbar" in text and "stimmt" not in text and "null" not in text
    assert "null" not in p.page.inner_text("body")
