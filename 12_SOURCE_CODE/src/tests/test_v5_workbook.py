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
    assert checked == 106
    assert not mism, mism
