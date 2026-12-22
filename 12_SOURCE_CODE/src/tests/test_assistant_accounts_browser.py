"""Browser tests: fee rows, per-file accounts, drag and drop, clipboard and profile round trip."""
import json

import pytest

from test_assistant_browser import browser, expect, files, open_page, process  # noqa: F401  (fixtures)

PAYPAL = "Datum;Name;Brutto;Gebühr;Währung\r\n02.03.2026;Kunde A;100,00;-2,49;EUR\r\n"
BANK = "Datum;Betrag;Name\r\n03.03.2026;10,00;B\r\n"


@pytest.fixture()
def two(tmp_path):
    a, b = tmp_path / "paypal.csv", tmp_path / "giro.csv"
    a.write_text(PAYPAL, encoding="utf-8")
    b.write_text(BANK, encoding="utf-8")
    return [str(a), str(b)]


def tsv(page, tmp_path):
    with page.expect_download() as d:
        page.click("#dltsv")
    p = tmp_path / "out.txt"
    d.value.save_as(p)
    return [line.split("\t") for line in p.read_bytes().decode("utf-8-sig").split("\r\n")]


def test_fee_rows_and_account_per_file(browser, files, two, tmp_path):  # noqa: F811 - pytest fixture
    ctx, page, log = open_page(browser, files["de"])
    page.set_input_files("#file", two)
    inputs = page.locator("#accts input")
    expect(inputs).to_have_count(2)
    inputs.nth(0).fill("PayPal")
    inputs.nth(1).fill("Giro")
    page.check("#feerows")
    page.fill("#feecat", "Gebühren")
    page.click("#run")
    page.wait_for_selector("#out:not(.hide)")
    rows = tsv(page, tmp_path)
    assert [(r[1], r[4], r[10]) for r in rows] == [("100,00", "Dienstleistungen", "PayPal"), ("-2,49", "Gebühren", "PayPal"), ("10,00", "", "Giro")]
    assert not log["errors"] and not log["net"] and not log["console"]
    ctx.close()


def test_drop_and_clipboard(browser, files, tmp_path):  # noqa: F811 - pytest fixture
    ctx, page, log = open_page(browser, files["de"])
    chromium = browser.browser_type.name == "chromium"
    if chromium:                                              # only Chromium lets a test read the clipboard back
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    data = page.evaluate_handle(
        "t => { const d = new DataTransfer(); d.items.add(new File([t], 'bank.csv', {type: 'text/csv'})); return d; }", BANK)
    page.dispatch_event("#drop", "drop", {"dataTransfer": data})
    expect(page.locator("#fname")).to_have_text("bank.csv")
    page.click("#run")
    page.wait_for_selector("#out:not(.hide)")
    # capture what the page hands to the clipboard, so the content is checked in every engine
    page.evaluate("() => { const w = navigator.clipboard.writeText.bind(navigator.clipboard);"
                  " navigator.clipboard.writeText = (t) => { window.__copied = t; return w(t); }; }")
    page.click("#tsv")
    assert page.evaluate("window.__copied").split("\t")[1] == "10,00"
    if chromium:
        expect(page.locator("#msg")).to_contain_text("1 ")
        assert page.evaluate("navigator.clipboard.readText()").split("\t")[1] == "10,00"
    assert not log["errors"] and not log["net"]
    ctx.close()


def test_profile_round_trip(browser, files, tmp_path):  # noqa: F811 - pytest fixture
    ctx, page, _ = open_page(browser, files["de"])
    page.fill("#account", "Sparkonto")
    page.fill("#feecat", "Bankgebühren")
    page.check("#feerows")
    page.fill("#fx", "USD=0,9")
    with page.expect_download() as d:
        page.click("#saveprofile")
    prof = tmp_path / "profile.json"
    d.value.save_as(prof)
    assert json.loads(prof.read_text(encoding="utf-8"))["values"]["feerows"] == "1"
    ctx.close()
    ctx, page, log = open_page(browser, files["de"])
    page.set_input_files("#profile", str(prof))
    expect(page.locator("#account")).to_have_value("Sparkonto")
    expect(page.locator("#feecat")).to_have_value("Bankgebühren")
    expect(page.locator("#fx")).to_have_value("USD=0,9")
    expect(page.locator("#feerows")).to_be_checked()
    assert not log["errors"]
    ctx.close()
