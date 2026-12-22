"""Regression tests for the independent review of the new features (fee rows, accounts, fiscal year, setup)."""
import datetime as dt
import os
import sys

import openpyxl

from test_engine_differential import js, same  # noqa: F401  (js is a fixture)
from test_assistant_browser import browser, files, open_page, process  # noqa: F401  (fixtures)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "generator"))
import build as B  # noqa: E402
import demo  # noqa: E402
import reference_v5  # noqa: E402
from lo_recalc import recalc  # noqa: E402

FEE = "Datum;Name;Währung;Brutto;Gebühr\n05.03.2026;Kunde A;{cur};100,00;{fee}\n"


def fee_data(cur="EUR", fee="-2,50"):
    return FEE.format(cur=cur, fee=fee).encode("utf-8")


def test_corrected_foreign_row_keeps_the_fee_converted(js):  # noqa: F811
    o = {"rules": [], "fxRates": {"USD": 0.9}, "feeRows": True, "overrides": {"2": {"amount": "91,00"}}}
    r = same(js, fee_data("USD", "-10,00"), o)
    assert [x["cents"] for x in r["rows"]] == [9100, -900]
    assert r["rows"][1]["origCur"] == "USD"


def test_positive_fee_is_flagged_and_can_be_booked_as_cost(js):  # noqa: F811
    r = same(js, fee_data(fee="3,20"), {"rules": [], "feeRows": True, "feeCategory": "F"})
    fee = r["rows"][1]
    assert (fee["cents"], fee["status"], fee["codes"]) == (320, "review", ["fee_row", "fee_positive"])
    r = same(js, fee_data(fee="3,20"), {"rules": [], "feeRows": True, "feeCategory": "F", "feeSign": "cost"})
    assert (r["rows"][1]["cents"], r["rows"][1]["status"]) == (-320, "ok")


def test_fee_added_after_a_fee_off_import_is_not_a_duplicate(js):  # noqa: F811
    first = same(js, fee_data(), {"rules": []})
    known = [x["key"] for x in first["rows"]]
    r = same(js, fee_data(), {"rules": [], "feeRows": True, "known": known})
    assert [x["dup"] for x in r["rows"]] == [1, 0]
    r = same(js, fee_data(), {"rules": [], "feeRows": True, "known": [x["key"] for x in r["rows"]]})
    assert [x["dup"] for x in r["rows"]] == [1, 1]


def test_account_label_added_later_still_finds_the_duplicate(js):  # noqa: F811
    plain = same(js, fee_data(), {"rules": []})["rows"][0]["key"]
    r = same(js, fee_data(), {"rules": [], "account": "PayPal", "known": [plain]})
    assert r["rows"][0]["dup"] == 1
    named = r["rows"][0]["key"]
    r = same(js, fee_data(), {"rules": [], "known": [named]})
    assert r["rows"][0]["dup"] == 1
    r = same(js, fee_data(), {"rules": [], "account": "Giro", "known": [named]})
    assert r["rows"][0]["dup"] == 0 and "dup_other_account" in r["rows"][0]["codes"]


def test_table_columns_match_and_fee_rows_cannot_be_edited(browser, files, tmp_path):  # noqa: F811
    p = tmp_path / "f.csv"
    p.write_bytes(fee_data())
    ctx, page, log = open_page(browser, files["de"])
    page.set_input_files("#file", str(p))
    page.check("#feerows")
    page.click("#run")
    page.wait_for_selector("#out:not(.hide)")
    assert page.locator("#thead th").count() == page.locator("#tbody tr").first.locator("td").count() == 15
    fee_row = page.locator("#tbody tr", has_text="Gebühr:")
    assert fee_row.locator("button").count() == 0
    assert not log["errors"]
    ctx.close()


def test_account_names_with_wildcards_and_repeats(tmp_path):
    ds = demo.make("de", "pro", "demo")
    rows = ds["v4"]["bdata"]
    for i, row in enumerate(rows):
        row["account"] = ["DE12****3456", "DE12999993456", "A?", "AB"][i % 4]
    ds["v4"]["brep_account"] = "DE12****3456"
    src = tmp_path / "w.xlsx"
    b = B.build(str(src), "pro", "de", "demo", ds=ds)
    w = openpyxl.load_workbook(src)
    sheet, a1 = b.out["brep_acct5_in"]
    w_name = sheet, "A" + a1[1:]
    ds["v4"]["brep_account"] = "DE12****3456"
    wb = openpyxl.load_workbook(recalc(str(src), str(tmp_path / "out")), data_only=True)
    exp = reference_v5.compute(ds, "pro", today=dt.date.today())
    mism = [(k, v, wb[b.out[k][0]][b.out[k][1]].value) for k, v in exp.items()
            if k.startswith("brep_") and abs(wb[b.out[k][0]][b.out[k][1]].value - v) > 0.005]
    assert not mism, mism[:8]
    assert w[w_name[0]][w_name[1]].value in (None, "")
    b.cache.clear()


def test_invalid_fiscal_month_is_reported(tmp_path):
    ds = demo.make("de", "basic", "demo")
    ds["fy_month"] = 4.5
    src = tmp_path / "m.xlsx"
    b = B.build(str(src), "basic", "de", "demo", ds=ds)
    wb = openpyxl.load_workbook(recalc(str(src), str(tmp_path / "out")), data_only=True)
    value = {k: wb[s][a].value for k, (s, a) in b.out.items() if k in ("setup_fymonth", "dq_fymonth")}
    assert value["setup_fymonth"].startswith("○") and value["dq_fymonth"] == 1


def test_setup_progress_has_a_cached_value_and_labels_are_not_calendar_bound(tmp_path):
    ds = demo.make("de", "basic", "demo")
    src = tmp_path / "s.xlsx"
    b = B.build(str(src), "basic", "de", "demo", ds=ds)
    assert any(s == b.sname("setup") and a == "B5" for s, a in b.fc)
    texts = [str(c.value) for ws in openpyxl.load_workbook(src) for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
    assert not [t for t in texts if "01.01.–31.12." in t]
