"""Accessibility of the Import Assistant with axe-core (WCAG 2.2 A and AA) in its main states. Automatic checks find only a part of all barriers."""
import sys

import pytest
from conftest import REPO, TOOLS

sys.path.insert(0, str(REPO / "12_SOURCE_CODE" / "src" / "engine"))
import build_assistant  # noqa: E402 - needs the path above

AXE = TOOLS / "node_modules" / "axe-core" / "axe.min.js"
CSV = "Buchungstag;Betrag;Buchungstext;Verwendungszweck\n02.03.2026;1.190,00;Kunde Muster GmbH;Zahlung\n03.03.2026;-850,00;Miete;Maerz\n03.03.2026;-850,00;Miete;Maerz\n99.99.2026;abc;kaputt;kaputt\n"
sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def chromium():
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    d = tmp_path_factory.mktemp("assistant")
    (d / "bank.csv").write_text(CSV, encoding="utf-8")
    return dict(zip(("de", "en"), build_assistant.build(str(d))[:2], strict=True)), d / "bank.csv"


def findings(chromium, pages, lang, state, scheme):
    """All violations as (rule, target, text)."""
    files, bank = pages
    ctx = chromium.new_context(color_scheme=scheme)
    page = ctx.new_page()
    page.goto(files[lang].as_uri())
    if state == "loaded":
        page.set_input_files("#fileBank", str(bank))
        page.wait_for_selector("#rows tbody tr")
        page.wait_for_selector("#bar.hide", state="attached")
    elif state != "start":
        page.click(f"#tab-{state}")
    page.wait_for_timeout(400)
    page.evaluate(AXE.read_text(encoding="utf-8"))
    res = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']})")
    ctx.close()
    assert len(res["passes"]) > 5, "axe did not examine the page"
    return [(v["id"], str(n["target"][0]), f"{v['id']} ({v['impact']}): {v['help']} - {n['target']} {n['failureSummary'][:300]}") for v in res["violations"] for n in v["nodes"]]


def left_out(rule, target):
    """Known gap: the grey text of rows that are left out has a contrast of 3.5 instead of 4.5."""
    return rule == "color-contrast" and target.startswith(".out")


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("state", ["start", "loaded", "move", "check"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_no_wcag_findings(chromium, pages, lang, state, scheme):
    found = [text for rule, target, text in findings(chromium, pages, lang, state, scheme) if not left_out(rule, target)]
    assert not found, "\n".join(found)


@pytest.mark.xfail(strict=True, reason="known gap: contrast of left-out rows is 3.5 instead of 4.5")
def test_left_out_rows_have_enough_contrast(chromium, pages):
    assert not [text for rule, target, text in findings(chromium, pages, "de", "loaded", "light") if left_out(rule, target)]
