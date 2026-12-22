"""Builds Professional/Ultimate workbooks, recalculates them with LibreOffice and compares the V5 sheets
with the independent reference (reference_v5.py). Run: python3 -m pytest tests/test_v5_workbook.py"""
import datetime as dt
import os
import sys

import openpyxl
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "generator"))
import build as B
import demo
import reference_v5
from lo_recalc import recalc

ERRORS = ("#", "Err:")


@pytest.mark.parametrize("tier,lang,mode", [(t, l, m) for t in ("pro", "ultimate") for l in ("de", "en") for m in ("demo", "empty")])
def test_v5_sheets_match_reference(tmp_path, tier, lang, mode):
    ds = demo.make(lang, tier, mode)
    src = tmp_path / f"{tier}_{lang}_{mode}.xlsx"
    b = B.build(str(src), tier, lang, mode, ds=ds)
    wb = openpyxl.load_workbook(recalc(str(src), str(tmp_path / "out")), data_only=True)

    bad = [(ws.title, c.coordinate, c.value) for ws in wb for row in ws.iter_rows() for c in row
           if isinstance(c.value, str) and c.value.startswith(ERRORS)]
    assert not bad, bad[:5]

    exp = reference_v5.compute(ds, tier, today=dt.date.today())
    flags = exp.pop("_flags")
    checked = 0
    mism = []
    for key, want in exp.items():
        sheet, a1 = b.out[key]
        got = wb[sheet][a1].value
        checked += 1
        if want is None:
            ok = isinstance(got, str)
        elif isinstance(want, tuple):
            ok = got == want[0 if lang == "de" else 1]
        else:
            ok = isinstance(got, (int, float)) and abs(got - want) <= 0.005
        if not ok:
            mism.append((key, want, got))
    for key, on in flags.items():
        sheet, a1 = b.out[key]
        got = wb[sheet][a1].value
        checked += 1
        if (got != "OK") != on:
            mism.append((key, on, got))
    assert checked == 143
    assert not mism, mism


@pytest.mark.parametrize("chosen", ["PayPal", "Giro"])
def test_bank_report_per_account_and_currency(tmp_path, chosen):
    ds = demo.make("de", "pro", "demo")
    rows = ds["v4"]["bdata"]
    for i, row in enumerate(rows):
        if i % 7 == 0:
            row.pop("account", None)                      # rows pasted without an account label
        if i % 11 == 0:
            row.update(cur="USD", fx=0.9, orig=round(row["amt"] / 0.9, 2))
    ds["v4"]["brep_account"] = chosen
    src = tmp_path / "a.xlsx"
    b = B.build(str(src), "pro", "de", "demo", ds=ds)
    wb = openpyxl.load_workbook(recalc(str(src), str(tmp_path / "out")), data_only=True)
    exp = reference_v5.compute(ds, "pro", today=dt.date.today())
    mism = [(k, v, wb[b.out[k][0]][b.out[k][1]].value) for k, v in exp.items()
            if k.startswith("brep_") and abs(wb[b.out[k][0]][b.out[k][1]].value - v) > 0.005]
    assert not mism, mism[:10]
    assert exp["brep_fx"] > 0 and exp["brep_acct_other_cnt"] > 0 and exp["brep_in_sum"] + exp["brep_out_sum"] > 0
